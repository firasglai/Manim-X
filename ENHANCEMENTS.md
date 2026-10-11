# Enhancements — render reliability and engine evaluation

Reference notes from an evaluation of two external projects. Not a plan of record: nothing
here is approved. Anything adopted needs a PRD amendment plus a record under
`docs/decisions/`, per `CLAUDE.md`.

**Goal driving all of this:** reduce render errors as far as possible, so the AI's first
render succeeds and the repair loop is rarely needed.

## Projects reviewed

| Project | What it is | Verdict |
| --- | --- | --- |
| [DozenTwelve/Papermorph](https://github.com/DozenTwelve/Papermorph) | Claude Code skill producing animated HTML/SVG web books from PDFs. MIT. | Do not integrate. Harvest authoring principles and QA rubric only. |
| [academa-labs/manimgx](https://github.com/academa-labs/manimgx) | Rust/wgpu reimplementation of Manim, ManimCE-compatible API, browser player, npm + pip packages, built for agents. MIT. | Do not fork or restart on it. Treat as a possible dependency. Evaluate with measurements. |

**Why not restart on ManimGX:** our value is the typed planning pipeline (31 schemas, 7
charters, approval gates, 28 decision records, 2,060-line PRD) and the Tauri app. ManimGX has
none of that — it is one layer below us, a renderer. Forking it means owning a GPU engine,
57k lines of their tests, and cross-platform wheel builds. Depending on it costs nothing and
stays maintained. MIT licensing means forking later is always available if they stall or
break us.

---

## Step 1 — Reduce first-render errors (highest priority, no external bet)

Two separate checkers. Neither needs ManimGX. Both attack the stated goal directly.

### 1a. Code checker — catch bad Manim code before rendering

`renderer/renderer_agent/scene_analysis.py` currently does only two things: parse for syntax
errors, and find classes deriving from `Scene` / `ThreeDScene` / `MovingCameraScene`. It does
**not** check whether the Manim API is used correctly. Every API mistake therefore costs a
full render to discover.

Checks to add, all static (no execution), on the AST we already build:

- **Unknown names.** Every `m.X` / imported Manim symbol exists in the pinned ManimCE 0.20.1
  surface. Catches hallucinated classes and functions.
- **Bad call signatures.** Required arguments present, keyword arguments real, argument
  counts plausible — matched against the installed ManimCE signatures via `inspect`.
- **Import policy.** Only allowed modules. Enforces FR-098: `manim_physics` appears only for
  a Physics task with an approved capability declaration, never for General, Math or
  Chemistry.
- **Scene shape.** A `construct` method exists; time actually advances (`self.play` /
  `self.wait` present); `self.add` alone is not mistaken for animation.
- **Known failure patterns.** A library of mistakes seen in our own render logs — wrong
  `MathTex` escaping, `ValueTracker` updaters keyed to frame count instead of elapsed time,
  animating a mobject never added to the scene.

Output: structured findings with line numbers, fed to the composer **before** any render is
attempted. A render is only queued once this passes.

**The library of failure patterns should be built from our own retained render logs and
`evals/` results, not invented.** That is what makes it fit our scenes rather than generic
Manim.

### 1b. Layout checker — catch scenes that render fine but look wrong

Adapted from `manimgx/src/manimgx/cli/diagnostics.py` (MIT; attribution goes in `NOTICE`).
It measures the live scene objects geometrically — no model, no cost, deterministic.

Defects detected:

| Kind | Check |
| --- | --- |
| `cut` | bounding box past a frame edge — reports distance and which side |
| `runs off` | note only: a line or graph leaving frame, off-screen, or camera-framed partial |
| `overlap` | two texts whose intersection exceeds 5% of the smaller one's area |
| `small` | text below a readable pixel height at 1080p |
| `crossing` | a shape's stroke or edge running through a text |
| `covered` | a shape drawn over more than 30% of a text |

Three design points that decide whether this is useful or merely noisy:

1. **Findings name the author's own variables.** Walk the Python stack outside the package
   and harvest the scene's local variable names, a few levels into groups. A finding reads
   `formula and label: texts overlap, t=1.5–2s (scene.py:42)` — a fixable instruction, unlike
   "frame 4 looks cluttered".
2. **Notes versus problems.** A graph deliberately leaving frame is marked "likely meant" and
   does not fail the check. Without this, the checker gets switched off.
3. **Fold repeats.** Four labels with the same defect report once, then "the same for
   label2, label3, label4". Otherwise the repair prompt floods and the model fixes only the
   first.

Pair it with the existing frame capture: number the findings and draw matching numbered
markers on the contact sheet, so the visual critic and the text report refer to the same
thing. ManimGX sizes tiles at 960×540, six to a sheet, with a note in the source that 330 px
tiles miss defects — worth reusing rather than rediscovering.

**Where it runs:** inside the isolated Manim subprocess, because it needs the live scene
graph. Nothing executes in the persistent agent, so the architecture boundary in `CLAUDE.md`
is unaffected. Findings return over JSONL as structured data.

**Ordering in the pipeline:** code checker (static, free) → render → layout checker
(geometric, free) → visual QA (Gemma, paid) → repair. Each stage is cheaper than the next and
removes work from it.

PRD surface touched: FR-086 (application-owned validation), FR-098 (Physics capability),
Decision 0018 (render-aware visual QA), Decision 0019 (Sol/Terra follow-up frames).

---

## Step 2 — Measure ManimGX beside ManimCE, commit to nothing

Add a second engine behind the existing seam (`renderer/renderer_agent/rendering/engine.py`,
`render_cli.py`), feature-flagged, CE remaining the default.

Render three scenes on both engines: `examples/basic-circle`, plus two real client scenes —
one Math, one Physics.

Record:

- wall-clock time, launch to finished MP4;
- whether ManimGX accepted the code unchanged;
- whether the output looks the same.

**The trap to plan for.** Their `CONTRIBUTING.md` states plainly: *"ManimGX takes its API from
Manim Community Edition: the same names and parameters. It does not take CE's behavior."* So
a scene can render without error and still look different. Our reference templates, composer
charter and eval baselines all encode CE *behavior*. They will not accept patches to make
ManimGX match CE.

**Blockers to confirm first:**

- Python: ManimGX needs ≥ 3.13; `renderer/pyproject.toml` declares ≥ 3.11.
- `manim-physics` 0.4.0 (FR-098) has no ManimGX equivalent, and ManimGX has no physics or
  chemistry plugin at all.

Deliverable: a decision record with the measurements in it.

---

## Step 3 — ManimGX for previews only, if the measurements hold

Previews today encode a 480p/15 MP4 through FFmpeg and retain it, every iteration. ManimGX
ships a browser player (`browser/src/player.ts`, `director.ts`, `protocol.ts`) and an npm
package, and our frontend is already a Tauri WebView — so a scene could play directly in the
app, with free scrubbing and no encode step. Combined with the render speed, Decision 0021's
duration-aware timeout largely stops mattering.

Keep ManimCE for final export until templates and the physics capability are settled.
Previews are cheap to be wrong about; client deliverables are not.

### Engine routing by category

Chemistry is a task category (FR-090) but is barred from `manim_physics` (FR-098), so
chemistry scenes are ordinary drawing — shapes, bonds, labels, LaTeX. They are not a
ManimGX problem.

| Category | Preview engine | Why |
| --- | --- | --- |
| General, Math | ManimGX | plain Manim drawing |
| Chemistry | ManimGX | plain Manim drawing; cannot import `manim_physics` by rule |
| Physics, no capability declared | ManimGX | hand-computed motion is ordinary Manim |
| Physics, `manim-physics` declared | ManimCE | no ManimGX equivalent for `Charge`, `ElectricField`, rigid-body simulation |

The capability is already a declared flag on the task, so routing is deterministic and known
before the render — no guessing, no fallback-on-failure path.

---

## Step 4 — Contribute upstream, do not fork

Their `CONTRIBUTING.md` asks for an issue first on anything non-trivial. If the layout
checker work is good and applies to their engine, offer it there: they maintain it, we
benefit, and we stay on the mainline.

Forking means inheriting a GPU driver matrix, 57k lines of tests, and three platforms' wheel
builds, then rebasing forever against an active 0.x project. MIT means forking stays
available later, with a real reason and a known-good commit.

---

## Also noted — audio ordering (separate from the above)

Narration should be **script-first, measured before render**, not audio-first authoring and
not video-first:

1. The scene script is authored (charters 06/07 already emit narration text, FR-099).
2. TTS runs on that text only to **measure** it — per-beat duration and word timestamps.
   Seconds of work, against minutes for a render.
3. The composer derives `run_time` / `wait` from those measurements.
4. Render once, mux.

Rendering first and fitting audio afterwards cannot work here: FR-111 forbids rate-stretching
picture or voice-over, and a clip longer than its slot blocks export — so video-first
systematically produces blocked exports. Word-level sync also cannot be retro-fitted into an
encoded file.

Both reviewed projects independently landed on this design:

- Papermorph marks narration text with `[[mark]]`, then resolves each mark to the start time
  of the following word via edge-tts word boundaries (`scripts/tts.py`).
- ManimGX ships it in the engine: `Scene.say("The derivative of [x squared] is [two x].",
  Indicate(x2), Write(dx))` sets `anim.run_time = max(anim.run_time, measured_span)` and
  caches speech beside the scene file keyed by text (`src/manimgx/scene.py:1605`).

For iteration, estimate durations from words-per-minute and skip TTS entirely; lock to
measured timings only before final export.

Currently out of scope: voice-over generation is an MVP non-goal (`docs/prd.md:176`) and
FR-118 bars per-scene audio. Adopting this needs a decision record and PRD amendment.

---

## Papermorph — what is worth taking

Nothing structural; its output is web pages, not video, and its pipeline assumes shell access
and PDF ingestion that our design excludes. Two things are worth borrowing:

- **Authoring principles** for charters 05/06/07: the animation is the argument, not
  decoration; open on the subject; one new thing at a time; same colour, same meaning; be
  exact (`≈ 4.47…`, never `= 4.47`); show the common mistake crossed out, then the right way.
  Charter wording is the layer `docs/agent-pipeline.md` permits revising — version plus
  SHA-256 bump in the manifest, offline rehearsal must still pass.
- **A sharper visual-QA rubric** from its `references/review.md`: text over drawings, labels
  colliding, anything clipped, a question card covering its subject, half-faded leftovers from
  the previous beat, geometry contradicting intended values, text unreadable at half size,
  inconsistent colours for one idea. Bump `PROMPT_VERSION` and refresh live evals.
