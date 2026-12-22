# Meeting notes — Manim generator: Project → Lesson → Scenes

Date: 2026-12-21
Status: Draft (to be completed with whiteboard notes / images 1–3)

## 1. Key decision

A **project** now contains a **lesson**, not just a scene. A lesson is an ordered set of **multiple scenes** that together teach one topic and export as one video.

```text
Project
 └── Lesson (topic, audience, objectives, language, target duration, visual style)
      ├── Scene 1  (spec → Manim code → preview)
      ├── Scene 2
      ├── ...
      └── Scene N
           └── ordered sequence + optional soundtrack → final MP4
```

The core technical problem: **the AI must know where every element is on screen** — what is placed where, what overlaps, what leaves the frame — without "looking" at the video.

## 2. End-to-end pipeline (prompt → final video)

```text
 Teacher prompt + sources (LaTeX/notes) + language + duration
   │
   ▼
 ① Interview ── AI asks only what is missing (audience, goals, phases, screen areas, motion)
   │
   ▼
 ② Lesson plan ── intent, sources, knowledge map, curriculum, math dossier
   │              + ordered list of scenes (goal + runtime each)
   ▼
 ③ GATE 1 (teacher approves the lesson plan)
   │
   ▼
 ④ Lesson style ── fonts, colors, shape language, safe margins, LAYOUT TEMPLATES
   │               (defined once, shared by every scene)
   ▼
 ── for each scene ───────────────────────────────────────────────
 ⑤ Storyboard ── shots in order, what the learner should see
 ⑥ Scene spec (LAYOUT CONTRACT) ── phases, screen areas, objects, anchors, timeline
 ⑦ GATE 2 (teacher approves storyboard + spec, with a layout wireframe preview)
 ⑧ Code generation ── Manim code places objects through areas/anchors, not raw numbers
 ⑨ Static checks ── syntax, safety, uses only declared areas/objects
 ⑩ Render + LAYOUT PROBE ── isolated render also writes the real position of every object
 ⑪ Layout check ── compare real positions vs. the spec (overlap, off-screen, wrong area, text too small)
 ⑫ Auto-repair ── numeric layout report sent back to the AI (max 2 tries)
 ⑬ Teacher review ── preview, edit code, or ask for changes ("move the graph left")
 ──────────────────────────────────────────────────────────────────
   │
   ▼
 ⑭ Assemble lesson ── order scenes, transitions, soundtrack, full-sequence preview
   │
   ▼
 ⑮ Final export ── high-quality render of all scenes → one video
```

## 3. How the AI knows where things are (the key part)

The AI can't see pixels, so we give it **coordinates in, measurements out**: it plans with coordinates and gets measured positions back as numbers.

### 3.1 Before the code: a shared screen model

- **One coordinate system for everyone.** The screen is a 0..1 grid (x left→right, y bottom→top) inside the safe margins. Manim's real frame (≈14.2 × 8 units at 16:9) is mapped to this by code, never by the AI.
- **Named areas.** Each phase of a scene splits the screen into named regions, e.g. `title` (top band), `main` (left 60 %), `side` (right 40 %), `caption` (bottom band). Already in the scene spec as `areas[].bounds {xMin, xMax, yMin, yMax}`.
- **Layout templates at lesson level.** A small set of reusable layouts (title card, split screen, full graph, equation + figure, recap) defined once in the lesson style, so all scenes look consistent and the AI picks a template instead of inventing coordinates.
- **Objects declared with a role and an anchor**, not just an area: `focal` / `supporting` / `annotation`, plus relative placement ("label `L1` next to point `A`, above-right") so geometry stays correct (a known failure today is fixed coordinates that contradict the math).
- **Lifecycle per phase:** each object `enter` / `persist` / `transform` / `dim` / `remove`, so the AI knows what is still on screen when a new element appears.

### 3.2 While writing code: place by name, not by number

- Provide a small layout helper library to the generated code, e.g. `place(obj, area="main", align="center", max_scale=...)`, `next_to_anchor(label, "A", direction=UR)`.
- The AI writes `place(graph, "main")`; the helper converts area → Manim coordinates and scales the object to fit.
- Static check rejects code that uses areas/objects not declared in the spec.

### 3.3 After rendering: measure, don't guess

- The isolated Manim render runs a **layout probe**: at the end of each phase (and at key timestamps) it records the bounding box of every object on screen → `layout-report.json`.
- Deterministic checks (no AI needed):
  - object outside the safe frame / cut off
  - object outside its assigned area
  - overlaps between objects that shouldn't touch (e.g. text over a curve)
  - text too small to read at 1080p
  - too many focal objects at once
  - objects that should have been removed are still visible
- Failures become a **numeric report** for the AI, e.g. `"label_L1 overlaps curve_f by 18 %, phase 2, t=6.4s; area 'side' overflow 0.07 on right"`. The AI fixes the code; max 2 automatic attempts, then the teacher decides.

### 3.4 For the teacher

- **Wireframe preview at Gate 2:** draw the spec's areas and object boxes per phase as a quick diagram before any code is written, so layout is approved early.
- **Overlay on the preview:** toggle area boundaries + detected problems on the rendered video.
- Change requests can reference areas/objects ("make `side` wider", "move `eq_1` to `caption`").

### 3.5 Optional later

- Send keyframes to a vision model as a second opinion. This was retired before (Decision 0032), so we only bring it back if the numeric layout checks miss real problems.

## 4. What already exists vs. what's new

| Area | Today | New / to build |
| --- | --- | --- |
| Project with multiple scenes, sequence, export | Yes | Frame as "lesson" in UI + data model |
| Whole-project plan + suggested scenes | Yes (Decisions 0047, 0059) | Make it the default entry point |
| Interview asks about areas/motion | Yes | — |
| Normalized areas in scene spec | Yes (`bounds` 0..1, safe margins) | Add anchors / relative placement per object |
| Shared style across scenes | Partial (style charter) | Lesson-level layout templates |
| Layout helper library for generated code | No | Build |
| Layout probe (real bounding boxes) | No | Build (runs inside isolated render only) |
| Deterministic layout checks + numeric repair loop | No (repair only on render errors) | Build |
| Wireframe preview / overlay for the teacher | No | Build |
| Scene transitions / continuity | No | To discuss |
| Batch "build all scenes" | No | To discuss (PRD non-goal today) |

## 5. Notes from the whiteboard (images 1–3)

_To fill in._

## 6. Open questions

- One project = one lesson, or can a project hold several lessons (a course)?
- Build scenes one by one with approval, or in batch after the lesson plan is approved?
- Narration / voice-over in scope? (Would drive scene timing.)
- Target lesson length and scenes per lesson?
- How many layout templates do we ship by default?

## 7. Action items

- [ ] Complete section 5 from the meeting images.
- [ ] Agree on the open questions with the client.
- [ ] Prototype the layout probe + `layout-report.json` on the sample scene.
- [ ] Draft the layout helper API (`place`, anchors) and the lesson layout templates.
- [ ] Decision record(s) under `docs/decisions/` for: lesson entity, layout probe/checks, batch generation (if adopted).
