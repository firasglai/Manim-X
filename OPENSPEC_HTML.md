# HTML engine and interactive exercises — OpenSpec working plan

Status: **H1 and H2 are verified and archived.
H3 HTML composition is implemented and archived with the live native smoke waived.
H4 layout evidence and selected-element chat are implemented, accepted natively on Windows and archived.
H5 interactive exercises are implemented and archived.
H6 chapters and lessons are implemented; see docs/chapters.md.
H7 Fit to slot is implemented, per lesson; see docs/scene-slot-fitting.md. H8 remains specified.**
H1 `add-engine-neutral-project-style` establishes shared tokens, frozen bindings,
cache identity and reviewed theme updates. Its evidence and acceptance limits are
in `docs/implementation-ledger.md`. Each subsequent change tracks its own
implementation tasks. `add-cursor-cli-agent-engine` remains on hold.
H0 ran on Windows on 2026-12-22 ([evidence](evals/spikes/papermorph-engine/README.md)):
gates 1–6 pass, gates 7–8 are measured, and the Papermorph engine is recommended without the
HyperFrames fallback. The owner approved that runtime on 2026-12-22. The
[duration-matched Windows benchmark](evals/spikes/papermorph-engine/evidence/h2-matched-windows-2026-12-26.md)
compares both scenes with ManimGX at preview and final settings. The
[native Intel macOS evidence](evals/spikes/papermorph-engine/evidence/h2-native-macos-2026-12-26.md)
completes task 1.2.

This file is the agreed shape of the work and the order to run it in. It is not a PRD and not a
decision record. Canonical rules stay in [`docs/prd.md`](docs/prd.md); progress and evidence stay
in [`docs/implementation-ledger.md`](docs/implementation-ledger.md). Delete this file once the last
change here is archived.

---

## 1. What this programme decides

| Decision | Value |
|---|---|
| Goal | Make explanatory videos with **Manim or HTML**, and make **interactive HTML exercises**, in the same project |
| Manim | **Kept.** ManimGX stays the Manim engine (Decision 0053). Manim is chosen per scene where it is stronger: equation morphing, 3D maths |
| HTML scene engine | A pinned, vendored copy of the **Papermorph engine** (`engine/` at `d4b436b8`, MIT; MathJax Apache 2.0). Owner-approved after Windows H0 on 2026-12-22; pinned Chromium headless shell for MP4 |
| Fallback HTML engine | HyperFrames (Apache 2.0) was the H0 fallback candidate; not needed after Windows H0 |
| Not chosen | Remotion (source-available licence, paid above three people, React build step) |
| Engine choice | **Choose Manim or HTML once when creating each scene.** The saved kind cannot switch or regenerate into the other engine. New scenes in the same lesson can choose differently; a project default affects later scenes only. The planner can inform an initial choice, never change a saved one. Manim means the verified ManimGX path; CE remains the explicit machine fallback under Decision 0053. Owner clarification 2026-12-22 supersedes the earlier switching proposal; absorbs deferred J2 |
| HTML video output | MP4, rendered by **seeking** each frame in an isolated headless Chromium process, then the existing normalize-and-concatenate export |
| Exercises | Interactive HTML only. Never exported as MP4. Questions never appear inside a video |
| Style | One project style charter (FR-083), read by Manim scenes, HTML scenes and exercises |
| Product structure | Project → Chapters (one `.tex` each) → Lessons (one `\section` each, one video) and Exercises. **H6**, after base video/exercise abilities. Source-free legacy projects stay usable |
| HTML editing | Click a semantic element/group in a sandboxed live authoring preview and submit an AI edit prompt. No direct dragging/resizing; MP4 remains a flattened video |
| Layout quality | Numeric findings guide user-driven AI chat. Visual warnings leave Export available; two automatic attempts per run do not limit later teacher prompts |
| Exercise beta | Interactive answers/feedback only in session memory; no progress persistence. Portable static HTML is intended for a later separate mobile WebView client |
| Deferred components | Manim-generated components embedded in HTML are outside this iteration |
| Papermorph skill | Not run inside the app. Its engine is vendored; its references are rewritten into charters; its scripts are re-implemented inside the architecture boundary (§5) |

### Why hybrid rather than replacing Manim

Manim is wired through about 320 files: the static gate, the ManimGX runtime, API retrieval, the
render cache, schemas and Decisions 0034–0057. The engine dispatch in
`renderer_agent/rendering/engine.py` and `engine_selection.py` already switches between ManimCE and
ManimGX, so a third engine is an addition, not a rewrite. Equation morphing and 3D maths remain
Manim's strengths; the Papermorph engine changes TeX parts' colour and opacity only, and moves
terms only as separate tokens.

### Why the Papermorph engine first rather than HyperFrames

One runtime then covers both outputs. Its frames are a pure function of beat time, so MP4 export is
exact and repeatable. Its exporter already drops question beats from the video, which is exactly the
product's split between watch-only lessons and interactive exercises. It ships graded question
types, maths helpers (number lines, planes, fractions, algebra tiles) and offline MathJax.
HyperFrames would need a second runtime for exercises, and two runtimes drift apart in look.

---

## 2. Facts

### 2.1 Source facts from Papermorph (H0 measurements in §2.2)

Source: `github.com/DozenTwelve/Papermorph`, `main`, read 2026-12-21.

- The engine is the repository's `engine/` folder: `engine.js`, `engine.css`, `math.js`,
  `units.*`, `volume.*`, `contents.*`, `book.css`, and `vendor/mathjax`. Each book keeps its own
  copy, synced by `scripts/engine.py`; "a book never breaks when the engine changes".
- The stage is SVG, `viewBox 0 0 1600 900` (900 × 1600 portrait). Animated elements carry a state
  object (`x y s r o d`, `a_<attr>`, `c_<attr>`) written to the DOM by `render()`.
- Timing is **beats**: each beat pairs a narration clip with timed actions; `m('word', dt)` keys an
  action to a word mark. H0 confirmed silent fixed-duration beats using `{ dur }`, including the
  engine's 0.6 s end hold.
- `scripts/export.py`: "the engine draws every frame as a pure function of the beat time, so frames
  are rendered by seeking, not by recording playback: the video is exact and the same on every
  run." Question beats are left out of the video, which then ends on a card pointing to the
  interactive lesson. Output is written to a temporary file and renamed when done.
- Export uses Python Playwright (Chromium and Firefox) and FFmpeg, run through `uv`.
- `?beat=N&t=S` opens a page at an exact moment, which is what a layout probe needs.
- Licence: MIT for the code; bundled MathJax under Apache 2.0; site pictures keep their own
  licences (not vendored).

### 2.2 H0 gates — Windows measured 2026-12-22

Gates 1–6 pass on Windows and gates 7–8 are measured. The owner approved Papermorph
`engine/` at `d4b436b8` with the pinned Chromium headless shell; Edge was rejected for MP4.
The table records the spike's gate criteria. H2 task 1.2 records the Intel macOS
containment, determinism and exercise checks and the Windows ManimGX comparison.

| # | Gate | Why it matters |
|---|---|---|
| 1 | Beats (one step of animation, normally timed to one narration clip) run with fixed durations and **no audio** | Narration is an open question (§10); scenes must work silent |
| 2 | Two existing corpus scenes port to the engine (`equation_reveal`, `circle_transformation` from `renderer/tests/fixtures/static_gate/corpus/`) | Proves the engine carries this product's content |
| 3 | Seek-based 1080p30 MP4 export with browser sandbox, fresh profile, **network disabled** and approved-resource-only access; reject unsupported containment | A working directory or static denylist alone does not establish the promised isolation. Record actual Windows/macOS platform limits |
| 4 | Two exports of the same scene are byte-identical in decoded frames | Preview cache identity (RE-11) depends on determinism |
| 5 | Semantic object/group IDs map to visible bounding boxes at known times; missing mappings report partial coverage | Enables H4 measurement and click-to-select editing without confusing nested SVG paths with teaching objects |
| 6 | One graded exercise runs offline from disk with no network and explicitly disabled progress persistence | Prove the beta export target; native mobile embedding remains later work |
| 7 | Chromium provisioning size and time on Windows; whether system Edge (`channel="msedge"`) is usable instead | Installer size and first-run cost |
| 8 | Render speed against ManimGX for the same two scenes | Sets the HTML preview timeout |

Results go to `evals/spikes/papermorph-engine/` and to the ledger, as A0's did. Measured
2026-12-22 on Windows; see that folder's README for each gate's result and its consequences for H2–H8.

After H0, implementation also verifies 480p15 previews and final 24/30/60 FPS in the supported
formats. No current test result proves these paths. If the runtime or platform policy fails,
record the measured fallback decision and revise the affected design before apply.

---

## 3. Target product structure

Implemented by H6 ([guide](docs/chapters.md)). A project from before H6 behaves as one chapter holding one
lesson, with its exercises in that chapter, until its teacher confirms the upgrade.

```text
Project
 ├── Settings     subject, language, audience level (typed once by the teacher; no file)
 ├── Style        the project style charter (FR-083), shared by every engine and every exercise
 └── Chapters (ordered)
      └── Chapter  ← one imported .tex file (checksum-locked, as latex_source.rs does today)
           ├── Chapter plan   generated from the .tex, approved by the teacher
           └── Items (ordered; lessons and exercises mixed freely)
                ├── Lesson    ← one \section → one video
                │    └── Scenes (ordered; each engine: html | manim)
                └── Exercise  → interactive HTML; zero, one or many per chapter, placed anywhere
```

Rules the owner confirmed on 2026-12-21:

- One `.tex` file is one chapter (example: `PH4 8 Puissance et énergie`).
- Each `\section` is one lesson; a lesson always ends up as exactly one video.
- `\subsection` headings are hints for scene splits, not fixed scenes.
- Lessons never contain questions. Questions exist only in exercises.
- An exercise always belongs to a chapter. A chapter may have no exercises, one per lesson, one at
  the end, or any mix.
- Exercise content comes from exercise blocks in the `.tex` when present, otherwise the AI writes
  it, with answers computed in code.
- There is no project-level course plan. The plan lives on each chapter.

---

## 4. Architecture after this programme

```text
React + TS + Zustand + Monaco
 -> bounded Tauri commands + render://job-event
  -> Rust project_manager + agent_manager (owns canonical paths, IDs)
   -> JSONL over one persistent stdin/stdout session (strict UTF-8)
    -> local Python renderer_agent
     -> offline schema + chain validation, charter rehearsal
     -> one isolated model child (planning OR composition)
     -> static gate: Python AST + ty (manim) | JS parse + policy (html)
     -> FIFO render queue -> one isolated render subprocess:
          ManimGX / ManimCE            (manim scenes)
          headless Chromium, no network (html scenes, exercise snapshots)
     -> FFmpeg normalize + concatenate (unchanged, engine-agnostic)

Exercise preview: sandboxed iframe (sandbox="allow-scripts", strict CSP, no network, no Tauri IPC)
Exercise export: static HTML folder written by Rust into the project's export directory
```

### 4.1 Non-negotiable

- Generated JavaScript executes **only** in the isolated Chromium render subprocess or in a
  sandboxed preview iframe. Never in the persistent agent, never in the app's main webview origin.
- The Chromium subprocess has network disabled, reads only its job directory and the vendored
  runtime, and receives the same filtered environment as the Manim subprocess (RE-06).
- The JS static gate parses the code and rejects network, dynamic code and storage APIs (`fetch`,
  `XMLHttpRequest`, `WebSocket`, `EventSource`, `import()`, `eval`, `Function`, `importScripts`,
  `navigator.sendBeacon`, external `src`/`href`) before anything runs. The exact list is H2's.
- The vendored runtime is hashed; the hash is part of preview cache identity, beside code, mode,
  preset, engine identity and asset metadata.
- Frontend passes IDs only. It never receives runtime paths, export roots or exercise source paths.
- Every scene keeps its initial engine. The preview's selection bridge carries bounded,
  host-validated object/source/time identity, never generated-content native authority.
- The mandatory HTML static policy fails closed if unavailable; it is separate from Manim's
  optional degraded type-check stage. Containment is enforced independently of static analysis.

---

## 5. Papermorph integration map

| Papermorph part | How it enters the app | Change |
|---|---|---|
| `engine/` runtime | Vendored under `renderer/html_runtime/papermorph-<version>/` with its licence; hash pinned | H2 |
| `references/lessons/maths.md`, `scenes.md`, `authoring.md` | Rewritten into an HTML scene composer charter | H3 |
| `references/lessons/questions.md`, `checks.md` | Rewritten into an exercise composer charter | H5 |
| `references/core/review.md`, overlap and blank-frame checks | Deterministic layout checks over the probe output | H4 |
| `scripts/export.py` (seek and encode) | Re-implemented as the Chromium render backend inside the render queue | H2 |
| `scripts/scorm.py` | Not taken now; SCORM export is a later candidate | — |
| Narration, TTS, music, picture-book puppets, maps, scroll stories | Not taken | — |
| The skill as a whole | Not run by the app. Developers may install it in their own agent for H0 reference material | H0 only |

The skill cannot run inside the app as-is: it expects to run scripts, call TTS services, ask the
user questions and start subagents, while the app's model child is read-only, tool-denied and
returns schema-validated JSON (Decision 0060, PRD §22.3).

---

## 6. Change ladder

```text
H0 spike (no OpenSpec change)
  -> H1 shared style -> H2 HTML render engine
                         +-> H3 HTML composition -> H4 layout + selected-element chat
                         +-> H5 interactive exercises
                 H3 + H5 -> H6 reviewed chapters from .tex
                 H2 + H3 -> H7 proportional fit -> H8 recording-driven generation
                 H6 + H8 -> explicit lesson-scoped recording integration
                 Later  -> generated voices / Manim components in HTML / mobile client
```

Integrate H1 before H2: both change the render/cache boundary and H2 retains H1's binding
identity. H5 needs H1/H2 but not H3/H4. H4 needs H2/H3; H6 waits for H3/H5. H7 needs H2/H3
and works before H6 on the implicit lesson. H8 needs H7; H6 is required only for explicit
lesson-scoped recordings. Integrate overlapping delta blocks in this order and preserve
earlier requirements; no step waives H0 or pulls a later implementation into its scope.

### Voice-over approach (owner decision, 2026-12-21)

Video first, audio after, is the default. The teacher creates scenes with the AI, imports the
client's recorded voice-over on the Sequence page, drags it into place and sets scene slots. That
works today at scene level (Phase 8, FR-108 to FR-118). H7 and H8 add finer sync without any voice
model. Generated voices are a later, separate study.

### H0 — Papermorph engine spike (no OpenSpec change)

Completed on Windows on 2026-12-22 against §2.2: gates 1–6 pass, gates 7–8 are measured,
and the owner approved Papermorph without the HyperFrames fallback. Evidence is in
`evals/spikes/papermorph-engine/`. See H2 task 1.2 for the follow-up measurements
and the ledger for the Windows application and queue acceptance evidence.

### H1 — One project style for every engine

```bash
openspec new change add-engine-neutral-project-style --goal "Make the project style charter the single source of colours, fonts, margins and layout templates for Manim scenes, HTML scenes and exercises, with application-generated bindings per engine"
```

**Touches:** `schemas/style-charter.schema.json` (engine-neutral tokens, normalized 0..1 layout
templates), a new binding generator in the agent (Manim constants module; CSS custom properties
matching the runtime's `book.css` variables), charters that read the style, `presets/`.
**Done when:** one style revision produces both bindings deterministically, both hash into cache
identity, and changing a token marks both engines' scenes theme-outdated (FR-087).

### H2 — HTML scene render engine

```bash
openspec new change add-html-scene-engine --goal "Render HTML scenes to MP4 in an isolated, network-disabled headless Chromium subprocess by seeking a vendored Papermorph runtime frame by frame, with a JavaScript static gate and engine identity in the preview cache key"
```

**Touches:** `rendering/engine.py` dispatch, `engine_selection.py`, `static_gate.py` (JS branch),
`jobs.py`, `dependency_check.py` and `python_runtime.rs` (Chromium readiness), scene data model
(`engine` field), `schemas/scene*.schema.json`, `runtime-status.schema.json`, `render_cli.py`,
`docs/architecture.md` and `docs/likec4/` (new process node).
**Done when:** a hand-written HTML scene previews and exports, mixed with a Manim scene in one
sequence export; a scene that calls `fetch` is rejected before render; killing the render leaves
the last good preview intact.

### H3 — HTML scene composition

```bash
openspec new change add-html-scene-composition --goal "Compose HTML against verified runtime APIs while preserving each scene's teacher-selected immutable engine and reviewed proposal workflow"
```

**Touches:** `planning/composer.py`, a new charter `charters/08-html-scene-composer.md` and the
composer manifest, `scene-spec.schema.json` (engine choice), `scene-code-proposal.schema.json`
(`language: html`), API retrieval over the runtime's own references.
**Done when:** a planned scene with `engine: html` produces a reviewable proposal, renders, and
eligible failures enter the existing bounded repair loop.

### H4 — Layout probe and deterministic layout checks

```bash
openspec new change add-layout-probe --goal "Record every element's bounding box per phase during the isolated render and check it against the scene specification's areas, reporting overlaps, off-frame content, wrong areas and unreadable text as numeric findings for bounded repair"
```

**Touches:** semantic object registry, in-render probe, `layout-report.schema.json`,
`html-selection.schema.json`, task findings/context, host-validated sandbox preview protocol
and overlay/selection UI. Manim parity, direct dragging/resizing and embedded components are deferred.
**Done when:** a seeded overlap has object/area/phase/time evidence; a real click attaches the
correct object and source/time to an AI prompt; normal proposal review applies; two automatic
attempts per run leave later user prompts available; visual findings do not disable Export.
Decision 0064 records the RE-13/FR-107 extension and isolation boundary.

### H5 — Interactive HTML exercises

```bash
openspec new change add-interactive-exercises --goal "Generate, review, preview in a sandboxed frame and export interactive HTML exercises with answers computed in code, on the same runtime and project style as HTML scenes"
```

**Touches:** new `schemas/exercise.schema.json`, an exercise composer charter, project data model
(exercise list under the implicit chapter), Rust export of a static folder, a sandboxed preview
component with a strict CSP, a new Tauri command surface (IDs only).
**Done when:** an approved exercise previews, grades supported equivalent/correct/incorrect
answers offline, exports a self-contained folder and cannot reach Tauri IPC. Reload resets all
answers/scores: upstream persistence is explicitly disabled. This is a teacher-facing beta;
the separate mobile WebView client and its native acceptance remain deferred (Decision 0062).

### H6 — Chapters, lessons and exercises from `.tex`

```bash
openspec new change add-chapters-from-tex --goal "Organise a project into chapters, one imported .tex file each, whose sections become lessons exported as one video each, with exercises placed freely between lessons"
```

**Touches:** `project.schema.json` (chapters, lessons, item order), `latex_source.rs` (one source
per chapter), a section reader, planning scope (project plan becomes chapter plan, Decisions 0047
and 0059), sidebar and Sequence views, migration of existing projects to "Chapter 1 → Lesson 1".
Decision 0065 specifies the data-model/planning change.
**Done when:** import proposes one lesson per section, re-import shows differences for review
before mutation, stable lesson IDs survive moved/renamed sections, shared educational context
participates in staleness, removed sections never auto-delete work, and legacy projects retain
their scenes/audio/history with exercises on the compatibility chapter.

**Implemented 2026-12-30.** Evidence and open limits are in `docs/implementation-ledger.md`.

### H7 — Fit a scene to its slot

```bash
openspec new change add-fit-scene-to-slot --goal "Proportionally rescale authored animations, pauses and key times into a reviewed scene revision that fits its slot, without changing picture or audio playback rate"
```

**Touches:** Sequence Fit action, an application-produced HTML timing/source proposal and a
bounded Manim code-only follow-up, paired timing/spec review, slot/source concurrency checks
and render duration proof. Uniform scaling includes every animation, pause, beat and key time.
**Done when:** the teacher reviews a new preview/revision, duration agrees within one frame at
requested FPS (rechecked at final FPS), old work stays recoverable and encoded media/audio rates
and markers are unchanged. Unsupported timing fails explicitly. Decision 0066 clarifies FR-111.

### H8 — Generate scenes from a recording

```bash
openspec new change add-recording-driven-generation --goal "Transcribe the project's recorded voice-over locally, split it by scene slot, and give scene planning and composition each scene's words, word times and duration so actions land on the spoken words"
```

**Touches:** explicit optional local speech setup/transcription, immutable script/timing and
per-slot mapping schemas, script correction/review, scene planning/composition context and
action/word timing evidence. Raw audio stays local; approved script excerpts/times go to the
selected AI engine through an explicit per-scene generation action. Mapping identity includes
audio offset, scene order/slots, scope and script revision, not only the recording hash.
**Done when:** actual action starts/duration agree with approved times within one frame at the
requested FPS, incomplete alignment is visible, corrected/shifted inputs stale dependent work,
and transcription failure leaves video-first authoring/export usable. Decision 0067 extends
FR-118/NFR-07 for H8; generated voices and raw-audio upload remain deferred.

---

## 7. Relationship to other work

- **ManimGX programme** (`OPENSPEC_MANIMGX.md`): continues independently. J1 rewrites the Manim
  charters; H3 adds a separate HTML charter, so neither blocks the other.
- **`add-cursor-cli-agent-engine`** (Decision 0060): **on hold** since 2026-12-21 by owner decision.
  Programme H must not depend on it. Both touch the composer's model-engine routing
  (`planning/engines.py`, `planning/sol.py`), so whichever lands second rebases on the other.
- **`add-manimgx-api-retrieval-index`** (A3, 18 of 26 tasks): unaffected; it grounds Manim scenes
  only. H3 adds the equivalent grounding for HTML scenes against the vendored runtime's API.
- **Lesson-pipeline meeting, 2026-12-21** (`docs/meetings/2026-12-21-lesson-pipeline.md`): its
  layout probe, layout helpers and lesson templates are H4 and H1; its lesson entity is H6.

---

## 8. Per-change working loop

Same as `OPENSPEC_MANIMGX.md` §9: read the PRD sections, `openspec new change`, write proposal →
specs → design → tasks, `openspec validate --strict`, implement, run `pnpm check` plus the Rust
checks, record evidence in the ledger, absorb the delta into `docs/prd.md` on archive.

Proposals name their step as `H1`–`H8`; H0 is an external measured prerequisite, not an OpenSpec
change. Existing scaffold commands above are historical creation recipes: continue the eight
existing changes rather than creating duplicates. Status/task checkboxes track implementation,
so all H1–H8 implementation tasks remain unchecked in this specification delivery.

---

## 9. Risk register

| Risk | Mitigation |
|---|---|
| The Papermorph engine is a small project with one maintainer | Vendored and pinned; never fetched at runtime; HyperFrames fallback measured in H0 if needed |
| AI-written JavaScript is a wider attack surface than AST-checked Python | Network-disabled isolated Chromium, sandboxed iframe with strict CSP, JS static gate, no Tauri IPC from generated code |
| Chromium adds installer or first-run size | H0 gate 7 measured 323.5 MiB for the pinned headless shell; system Edge was rejected for MP4 |
| Two engines drift in look | H1 makes one style charter the only source, with generated bindings |
| Beats assume narration | H0 gate 1; if it fails, H2 adds fixed-duration beats to the vendored copy and records the patch |
| Scope creep into narration, SCORM or learner tracking | Out of scope until a decision record adds them (§10) |

---

## 10. Decisions and deferred questions

Deferred beyond this iteration:

1. Generated voices: which voice model, and whether an online service is acceptable under NFR-07.
   A separate study after H8; it would reuse H8's word timings. Until then beats use fixed
   durations (H0 gate 1).
2. Native mobile-client implementation and its Android/iOS WebView acceptance matrix. Current
   exports are portable static HTML and ordinary MP4; no native bridge is required by the beta.
3. SCORM or platform-specific packaging, progress integration and generated Manim components
   inside HTML. These require separate changes and are not prerequisites for this iteration.

Technical direction: Python Playwright in the managed renderer environment, an explicitly
provisioned pinned Chromium build, mandatory HTML policy and isolated worker capture. H0's
runtime/containment evidence remains an explicit implementation prerequisite; a failed gate
requires a measured decision and design revision, not an implicit fallback or weaker sandbox.

Owner clarifications, 2026-12-22:

- Engine is chosen once per scene; later scenes in one lesson can choose differently.
- Click an HTML element/group and request an AI edit; defer dragging/resizing and embedded
  Manim components. Selected context is object/source/time plus source/spec/style/API/measurements.
- Visual findings leave Export available. Keep teacher-driven chat open; two automatic repairs
  per run are not a lifetime cap on follow-up messages.
- Exercise beta stores no learner progress and is intended for a later separate mobile WebView.
- Re-import shows differences for review and preserves existing lessons/media/history.
- Fit proportionally rescales all animations and pauses, then presents a reviewed result.
- Local transcription extracts the spoken script and times; approved text/times are sent to
  the selected AI engine for relevant scene generation, while the recording stays local.

Answered by the owner, 2026-12-21:

- Exercises never get a video version. They are interactive HTML only.
- Exported exercises save no learner progress. Progress belongs to a separate client platform
  that will hold the videos and exercises.
- The teacher gets an engine picker: Manim (ManimGX) or HTML. ManimCE stays a hidden per-machine
  fallback (§1).
- Voice-overs: video first, audio after, using the existing Sequence page; H7 and H8 add finer
  sync from the client's recording; voice generation comes later, after choosing a voice model.
  Papermorph's approach, for reference: a narration file per chapter with `[[mark]]`
  before the words actions wait for; `tts.py` (Edge online or Kokoro local, free) or `eleven.py`
  (ElevenLabs, paid) writes a clip per beat and `timings.js`; paid clips get word times from local
  faster-whisper.

---

## 11. Specification review map

Each proposal lists its complete capability delta set; the links below open the main new
behavior contract, design and implementation checklist. See H2 task 1.2
for the Intel macOS H0 follow-up and the Windows ManimGX comparison.

| Step | Main behavior contract | Design | Tasks |
|---|---|---|---|
| H1 | [Project style bindings](openspec/changes/archive/2026-12-26-add-engine-neutral-project-style/specs/project-style-bindings/spec.md) | [Design](openspec/changes/archive/2026-12-26-add-engine-neutral-project-style/design.md) | [Tasks](openspec/changes/archive/2026-12-26-add-engine-neutral-project-style/tasks.md) |
| H2 | [HTML rendering](openspec/changes/archive/2026-12-26-add-html-scene-engine/specs/html-scene-rendering/spec.md), [immutable engine choice](openspec/changes/archive/2026-12-26-add-html-scene-engine/specs/scene-engine-selection/spec.md) | [Design](openspec/changes/archive/2026-12-26-add-html-scene-engine/design.md) | [Tasks](openspec/changes/archive/2026-12-26-add-html-scene-engine/tasks.md) |
| H3 | [HTML composition](openspec/specs/html-scene-composition/spec.md) | [Design](openspec/changes/archive/2026-12-27-add-html-scene-composition/design.md) | [Tasks](openspec/changes/archive/2026-12-27-add-html-scene-composition/tasks.md) |
| H4 | [Layout and selected-element chat](openspec/specs/layout-probe/spec.md) | [Design](openspec/changes/archive/2026-12-29-add-layout-probe/design.md) | [Tasks](openspec/changes/archive/2026-12-29-add-layout-probe/tasks.md) |
| H5 | [Interactive exercises](openspec/specs/interactive-exercises/spec.md) | [Design](openspec/changes/archive/2026-12-30-add-interactive-exercises/design.md) | [Tasks](openspec/changes/archive/2026-12-30-add-interactive-exercises/tasks.md) |
| H6 | [Course structure and reviewed updates](openspec/changes/add-chapters-from-tex/specs/course-structure/spec.md) | [Design](openspec/changes/add-chapters-from-tex/design.md) | [Tasks](openspec/changes/add-chapters-from-tex/tasks.md) |
| H7 | [Scene-slot fitting](openspec/changes/add-fit-scene-to-slot/specs/scene-slot-fitting/spec.md) | [Design](openspec/changes/add-fit-scene-to-slot/design.md) | [Tasks](openspec/changes/add-fit-scene-to-slot/tasks.md) |
| H8 | [Recording word timings](openspec/changes/add-recording-driven-generation/specs/recording-word-timings/spec.md), [timing-driven composition](openspec/changes/add-recording-driven-generation/specs/timing-driven-composition/spec.md) | [Design](openspec/changes/add-recording-driven-generation/design.md) | [Tasks](openspec/changes/add-recording-driven-generation/tasks.md) |
