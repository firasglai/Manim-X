# Enhancements — render reliability and engine evaluation

Reference notes from an evaluation of two external projects. Not a plan of record: nothing
here is approved. Anything adopted needs a PRD amendment plus a record under
`docs/decisions/`, per `CLAUDE.md`.

**Priority driving this document:** make the AI's Manim code render correctly the first time.
Everything below is ordered by how directly it serves that. Scene generation and render
reliability come first; the web-book work comes last.

## Projects reviewed

| Project | What it is | Verdict |
| --- | --- | --- |
| [academa-labs/manimgx](https://github.com/academa-labs/manimgx) | Rust/wgpu reimplementation of Manim, ManimCE-compatible API, browser player, npm + pip packages, built for agents. MIT. | Do not fork or restart on it. Treat as a possible dependency. Evaluate with measurements. |
| [DozenTwelve/Papermorph](https://github.com/DozenTwelve/Papermorph) | Claude Code skill producing animated HTML/SVG web books from PDFs. MIT. | Lowest priority. Do not integrate. Harvest authoring principles only, later. |

**Why not restart on ManimGX:** our value is the typed planning pipeline (31 schemas, 7
charters, approval gates, 28 decision records, 2,060-line PRD) and the Tauri app. ManimGX has
none of that — it is one layer below us, a renderer. Forking it means owning a GPU engine,
57k lines of their tests, and cross-platform wheel builds. Depending on it costs nothing and
stays maintained. MIT licensing means forking later is always available if they stall or
break us.

---

## Step 0 — Environment and version decisions (do before Step 1)

### ManimCE is four releases behind

We pin `manim==0.20.1`. Current upstream is **v0.22.0, released 8 October 2026**
(0.21.0 and 0.22.0 both landed after our pin). Minimum Python is now 3.11 and **Python 3.14
is supported**.

Upgrading is worth doing on its own merits — four releases of bug fixes in geometry, hashing
and typing — and it removes the Python-version obstacle to evaluating ManimGX.

### One virtual environment, not two

Earlier notes suggested a second venv for ManimGX. **Prefer raising the floor and keeping one
environment.** Two interpreters in a shipped desktop app means two installs to keep in sync
and two sets of failure modes on a client machine, for no gain.

Coexistence looks feasible: the packages have different names and different import names, and
their dependency sets are small and mostly disjoint.

| | ManimGX requires |
| --- | --- |
| Python | ≥ 3.13 |
| numpy | ≥ 2.4.3 |
| pillow | ≥ 12.2.0 |
| others | skia-pathops, networkx, svgelements, typer, isosurfaces, own font packages |

The engine is vendored in the wheel — no separate FFmpeg, LaTeX or GPU install. The only
plausible clash is the `numpy` / `pillow` / `skia-pathops` floors against whatever ManimCE
resolves to, which a newer ManimCE makes less likely. **Verify with the pip resolver rather
than assuming**: that takes under a minute and settles the question.

Proposed: raise `requires-python` to `>=3.13`, upgrade ManimCE, one venv. Keep the
`EVS_PYTHON_BIN` override as the escape hatch if a second interpreter ever proves necessary.

### manim-physics is a dead dependency — this is the real constraint

`manim-physics` 0.4.0 is the latest release, from **April 2024** — two and a half years old.
Its declared constraint is `manim >=0.18.0,<0.19.0`. It therefore **does not support our
current 0.20.1 either**; `renderer/scripts/install-physics-capability.ps1` exists precisely to
force it in against its own metadata.

Consequences:

- Upgrading ManimCE does not break the physics capability — **it is already unsupported**, and
  upgrading only widens an existing gap.
- The plugin is effectively unmaintained. Planning the Physics category around it is a
  standing risk independent of any engine decision.
- The alternative is hand-computed physics: calculate positions in Python and animate them
  with ordinary Manim. This is what ManimGX's own physics examples do (colliding blocks,
  Galton board, spinning tops, Lagrange points) and it works on any engine.

Recommended: treat replacing `manim_physics` with hand-computed motion as its own increment,
and decide it on the merits rather than letting it block the engine evaluation. PRD surface:
FR-098, Decision 0015.

### Visual QA removal is a separate cleanup

The Gemma / OpenRouter visual critic is no longer used. It is still referenced across roughly
28 files — `renderer/renderer_agent/visual_qa.py`, `model_health.py`, `agent.py`, three test
modules, `schemas/visual-qa-run.schema.json` plus two other schemas, Rust in
`agent_manager.rs` / `project_manager.rs` / `lib.rs`, frontend in `EditWorkspace.tsx`,
`SettingsWorkspace.tsx`, `visualQaConsent.ts`, `README.md`, `QUICKSTART.md`, `CLAUDE.md`,
`docs/prd.md`, `docs/agent-pipeline.md` and `docs/decisions/0018-render-aware-visual-qa-critic.md`.

Removing it cleanly needs its own increment: delete the code and schema, drop the frontend
consent surface and settings, remove `OPENROUTER_API_KEY` from `CLAUDE.md` / `.env.example`,
amend the PRD, and add a decision record superseding 0018. **The layout checker in Step 1b is
the replacement** — deterministic, free, and it names the offending variables, which the
critic never could.

---

## Step 1 — Reduce first-render errors (highest priority)

Two checkers. Neither needs ManimGX, and together they are where the error reduction comes
from. Do them as one piece of work.

### 1a. Code checker — catch bad Manim code before rendering

`renderer/renderer_agent/scene_analysis.py` is 44 lines and does only two things: parse for
syntax errors, and find classes deriving from `Scene` / `ThreeDScene` / `MovingCameraScene`.
It does **not** check whether the Manim API is used correctly, so every API mistake costs a
full render to discover. This is the single largest source of avoidable failed renders.

Checks to add, all static (no execution), on the AST we already build:

- **Unknown names.** Every Manim symbol used exists in the pinned ManimCE surface. Catches
  hallucinated classes and functions.
- **Bad call signatures.** Required arguments present, keyword arguments real, counts
  plausible — matched against the installed ManimCE signatures via `inspect`, so the checker
  follows the pinned version automatically instead of hard-coding an API list.
- **Import policy.** Only allowed modules. Enforces FR-098 mechanically: `manim_physics`
  appears only for a Physics task with an approved capability declaration, never for General,
  Math or Chemistry.
- **Scene shape.** A `construct` method exists; time actually advances (`self.play` /
  `self.wait` present); `self.add` alone is not mistaken for animation.
- **Known failure patterns.** A library of mistakes taken from our own retained render logs
  and `evals/` results — wrong `MathTex` escaping, `ValueTracker` updaters keyed to frame
  count instead of elapsed time, animating a mobject never added to the scene.

The failure-pattern library **must be mined from our own logs, not invented.** That is what
makes it fit our scenes rather than generic Manim, and it is the part that keeps paying off.

Output: structured findings with line numbers, returned to the composer **before** any render
is queued. A render only starts once this passes.

### 1b. Layout checker — catch scenes that render but look wrong

Adapted from `manimgx/src/manimgx/cli/diagnostics.py` (MIT; attribution goes in `NOTICE`).
It measures the live scene objects geometrically — no model, no API call, no cost,
deterministic. It replaces the removed visual critic.

| Kind | Check |
| --- | --- |
| `cut` | bounding box past a frame edge — reports distance and which side |
| `runs off` | note only: a line or graph leaving frame, off-screen, or camera-framed partial |
| `overlap` | two texts whose intersection exceeds 5% of the smaller one's area |
| `small` | text below a readable pixel height at 1080p |
| `crossing` | a shape's stroke or edge running through a text |
| `covered` | a shape drawn over more than 30% of a text |

Three design points decide whether this is useful or merely noisy:

1. **Findings name the author's own variables.** Walk the Python stack outside the package and
   harvest the scene's local variable names, a few levels into groups. A finding reads
   `formula and label: texts overlap, t=1.5–2s (scene.py:42)` — a fixable instruction, and
   something the frame-sampling critic could never produce.
2. **Notes versus problems.** A graph deliberately leaving frame is marked "likely meant" and
   does not fail the check. Without this, the checker gets switched off.
3. **Fold repeats.** Four labels with the same defect report once, then "the same for label2,
   label3, label4". Otherwise the repair prompt floods and the model fixes only the first.

**Where it runs:** inside the isolated Manim subprocess, because it needs the live scene
graph. Nothing executes in the persistent agent, so the architecture boundary in `CLAUDE.md`
is unaffected. Findings return over JSONL as structured data.

### Resulting pipeline

```
code checker (static, free)
  → render
    → layout checker (geometric, free)
      → bounded repair, with named variables and line numbers
```

No model-based critique stage. Each check is free and deterministic, and the repair step
finally receives information specific enough to act on — which is what makes a second attempt
different from the first.

PRD surface touched: FR-086 (application-owned validation), FR-098 (Physics capability),
Decision 0018 (superseded), Decision 0019 (Sol/Terra follow-up frames).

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
Manim Community Edition: the same names and parameters. It does not take CE's behavior."* So a
scene can render without error and still look different. Our reference templates, composer
charter and eval baselines all encode CE *behavior*. They will not accept patches to make
ManimGX match CE.

Prerequisites from Step 0: Python floor at 3.13, and the physics question separated out so it
does not block the measurement.

Deliverable: a decision record with the measurements in it.

---

## Step 3 — ManimGX for previews only, if the measurements hold

Previews today encode a 480p/15 MP4 through FFmpeg and retain it, every iteration. ManimGX
ships a browser player (`browser/src/player.ts`, `director.ts`, `protocol.ts`) and an npm
package, and our frontend is already a Tauri WebView — so a scene could play directly in the
app, with free scrubbing and no encode step. Combined with the render speed (they measure
90.6× against ManimCE on five scenes at 1080p60), Decision 0021's duration-aware timeout
largely stops mattering.

Keep ManimCE for final export until templates and the physics question are settled. Previews
are cheap to be wrong about; client deliverables are not.

### Engine routing by category

Chemistry is a task category (FR-090) but is barred from `manim_physics` (FR-098), so
chemistry scenes are ordinary drawing — shapes, bonds, labels, LaTeX. They are not a ManimGX
problem.

| Category | Preview engine | Why |
| --- | --- | --- |
| General, Math | ManimGX | plain Manim drawing |
| Chemistry | ManimGX | plain Manim drawing; cannot import `manim_physics` by rule |
| Physics, no capability declared | ManimGX | hand-computed motion is ordinary Manim |
| Physics, `manim-physics` declared | ManimCE | no ManimGX equivalent for `Charge`, `ElectricField`, rigid-body simulation |

The capability is already a declared flag on the task, so routing is deterministic and known
before the render — no guessing and no fallback-on-failure path. If the physics capability is
eventually replaced with hand-computed motion, the last row disappears and every category
previews on ManimGX.

---

## Step 4 — Contribute upstream, do not fork

Their `CONTRIBUTING.md` asks for an issue first on anything non-trivial. If the layout checker
work is good and applies to their engine, offer it there: they maintain it, we benefit, and we
stay on the mainline.

Forking means inheriting a GPU driver matrix, 57k lines of tests, and three platforms' wheel
builds, then rebasing forever against an active 0.x project. MIT means forking stays available
later, with a real reason and a known-good commit.

---

## Step 5 — Narration ordering (after render reliability is solved)

Narration should be **script-first, measured before render** — not audio-first authoring, and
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

- ManimGX ships it in the engine: `Scene.say("The derivative of [x squared] is [two x].",
  Indicate(x2), Write(dx))` sets `anim.run_time = max(anim.run_time, measured_span)` and caches
  speech beside the scene file keyed by text (`src/manimgx/scene.py:1605`).
- Papermorph marks narration text with `[[mark]]`, then resolves each mark to the start time of
  the following word via edge-tts word boundaries (`scripts/tts.py`).

For iteration, estimate durations from words-per-minute and skip TTS entirely; lock to measured
timings only before final export.

Currently out of scope: voice-over generation is an MVP non-goal (`docs/prd.md:176`) and FR-118
bars per-scene audio. Adopting this needs a decision record and PRD amendment.

---

## Step 6 — Papermorph borrows (lowest priority, last)

Nothing structural. Its output is web pages rather than video, and its pipeline assumes shell
access and PDF ingestion that our design excludes. Two things are worth taking, once render
reliability and the engine question are settled:

- **Authoring principles** for charters 05/06/07: the animation is the argument, not
  decoration; open on the subject; one new thing at a time; same colour, same meaning; be
  exact (`≈ 4.47…`, never `= 4.47`); show the common mistake crossed out, then the right way.
  Charter wording is the layer `docs/agent-pipeline.md` permits revising — version plus
  SHA-256 bump in the manifest, and offline rehearsal must still pass.
- **A defect list for the layout checker and for human review**, from its
  `references/review.md`: text over drawings, labels colliding, anything clipped, a question
  card covering its subject, half-faded leftovers from the previous beat, geometry
  contradicting intended values, text unreadable at half size, inconsistent colours for one
  idea. Several of these are already covered by Step 1b; the remainder are candidates for
  extending it, or for the human review checklist.
