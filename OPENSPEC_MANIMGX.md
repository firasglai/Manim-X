# ManimGX migration — OpenSpec working plan

Status: **plan only. Nothing here has been run.** This file is the agreed shape of the
work, the exact commands to run, and the order to run them in. It is not a PRD and not a
decision record; both of those still get written where `CLAUDE.md` says they go.

Canonical rules stay in [`docs/prd.md`](docs/prd.md). Progress and evidence stay in
[`docs/implementation-ledger.md`](docs/implementation-ledger.md). This file is scaffolding
and should be deleted once the last change here is archived.

---

## 1. What this migration decides

| Decision | Value |
|---|---|
| Primary render engine | **ManimGX** (Rust + wgpu), default and the only engine provisioned |
| ManimCE | Retained as a directory slot only; not provisioned, not selectable yet |
| Engine switching | Directory layout supports it now; settings UI is future work |
| Reference + project templates | **Removed**, to avoid version-pin collisions |
| Educational planning scope | Moves from **scene-scoped** to **project-scoped** |
| Project LaTeX source | Optional at project creation, attachable later |
| Scene generation | **Sequential**, one at a time. No parallel subagents |
| Keyword surface | `keyword_surface.py` deleted; replaced by ManimGX static types via `ty` |

### Why ManimGX first rather than dual-engine first

Both the engine track and the planning-scope track end by rewriting charters 01–07.
Running them in either order with two first-class engines means writing those charters
twice. Committing to ManimGX as the single target collapses that to one rewrite.

### Why templates are removed rather than ported

`MANIM_VERSION` is stamped into template descriptors and a mismatch rejects the template
outright (`reference_template_library.rs:108`, plus eight sites in `template_library.rs`).
Changing the default engine silently invalidates the whole catalog. Porting the catalog is
not worth doing before the engine is proven, and leaving it in place produces a confusing
"templates disappeared" failure. Removing it is the honest option.

---

## 2. Runtime environment layout

### Today

```
<app-data>/runtime/
  venv/           <- single hardcoded path, python_runtime.rs:227
  logs/
```

One environment. `RUNTIME_PACKAGES` pins `manim==0.22.0` + `imageio-ffmpeg`.
`REQUIRED_MODULES` includes `manim`, so a runtime without ManimCE reports unusable.

### After

```
<app-data>/runtime/
  envs/
    manimgx/      <- provisioned on first run. Default. The only one that exists.
    manim-ce/     <- reserved name. Nothing creates it until a future setting asks.
  logs/
```

`managed_python(root)` becomes `managed_python(root, engine_id)` resolving
`root/envs/<engineId>/...`. The active engine id is a constant today (`"manimgx"`) and a
settings read later. That is the entire cost of "switchable from settings as future work":
pick the directory shape now, wire the setting whenever.

### First-run install, after this change

One wheel. No ManimCE. **No LaTeX distribution** (ManimGX typesets through Typst with
bundled fonts). This is a materially smaller and more reliable first run than today.

### Constants that become engine-scoped

In `apps/desktop/src-tauri/src/python_runtime.rs`:

| Constant | Line | Change |
|---|---|---|
| `RUNTIME_PACKAGES` | 63 | `manim==0.22.0`, `imageio-ffmpeg` -> `manimgx==<pin>` |
| `REQUIRED_MODULES` | 73 | `manim` -> `manimgx` |
| `SUPPORT_MODULES` | 78 | unchanged (`bm25s`, `jsonschema`, `yaml`) |
| `MANIM_VERSION` | 48 | replaced by `ENGINE_ID` + `ENGINE_VERSION` |

Keep these flat constants. Do **not** build an engine descriptor table for an engine that
is not being shipped.

### Non-negotiable

Engine identity joins the preview cache key. `engine.py:450` currently feeds
`manimVersion`; it must feed `engineId` **and** `engineVersion`. Without this, a cache
entry written by one engine is served for the other the moment the setting lands. Silent
wrong-preview is the worst failure class in this app.

### Licensing

ManimGX native wheels bundle x264 and are **GPL-3.0-or-later as a whole** (ManimGX's own
code is MIT). After this migration the installer provisions that wheel on every machine.
That is the product's licensing position, not a footnote. **Settle it before Change A1.**

---

## 3. Agent pipeline, before and after

### Before — everything is scene-scoped

```
one task == one scene (5-60s)
   |
   v
 plan-mode interview            topics: intent, phases, areas, motion-lifecycle
   |
   v
 educational checkpoint         charters 1-4, ONE Codex call PER SCENE
   intent-brief, source-pack, knowledge-map, curriculum, math-dossier
   |
   v
 educational gate (human)       per scene
   |
   v
 production checkpoint          charters 5-6
   style-charter? + storyboard + scene-spec
   |
   v
 production gate (human)        per scene
   |
   v
 composer (charter 07) -> scene-code-proposal -> isolated preview
```

Consequence: scene 3's curriculum knows nothing about scene 1's. Symbol identities,
citation IDs and the teaching arc are re-invented per scene. For a multi-scene lesson this
is a defect, not a preference.

### After — educational package is project-scoped

```
PROJECT CREATED
   |
   +-- optional .tex attach     (skippable, attachable later, same pattern as FR-108 soundtrack)
   |
   v
 PROJECT interview              topics: outcome, audience, total duration, lesson arc, scope-out
   |
   v
 PROJECT educational checkpoint charters 1-4, ONE Codex call PER PROJECT
   intent-brief, source-pack, knowledge-map, curriculum, math-dossier
   |
   v
 PROJECT educational gate       approved ONCE, freezes the lesson plan
   |
   v
 curriculum emits the scene list + allocates the project duration per scene
   |
   v
 ===== per scene, SEQUENTIALLY =====
   |
   +-- scene interview          topics: phases, areas, motion-lifecycle
   |
   v
 production checkpoint          charters 5-6, reuses project package + active style
   storyboard + scene-spec (with entryState / exitState continuity)
   |
   v
 production gate (human)        per scene
   |
   v
 composer (charter 07) -> scene-code-proposal -> isolated preview
   |
   v
 next scene, carrying exitState forward as the next scene's entryState
```

### What moves scope

| Artifact | Before | After |
|---|---|---|
| intent-brief | task | **project** |
| source-pack | task | **project** |
| knowledge-map | task | **project** |
| curriculum | task | **project**, and it emits the scene list |
| math-dossier | task | **project** |
| style-charter | project already (FR-084) | unchanged |
| storyboard | task | scene |
| scene-spec | task | scene |

Five artifacts promote. Two stay. **No ninth artifact is added** — this stays inside
Decision 0003's freeze on artifact types, but it *does* change stage ownership and gate
placement, which Decision 0003 also froze. That amendment is Change B0 and is mandatory.

### Precedent this follows

Two shipped patterns, not an invention:

- **FR-084 style-charter** — bootstrap on the first task, approval activates it as the
  project theme, later tasks use `styleMode: reuse` and omit it. Exactly the shape the
  educational package needs.
- **FR-108 optional soundtrack** — offered at project creation, skippable, attachable
  later, hashed copy into project-owned storage, frontend never keeps the original path.
  Exactly the shape the optional `.tex` needs.

### Biggest expected quality win

Charter 04's mandate is stable symbol identities. Today that stability is guaranteed inside
one 5-60s scene and nowhere else — scene 1's `x` and scene 9's `x` are independently
invented. Project-scoping the math dossier makes symbol identity enforceable across the
whole video. Same for citations: one `.tex` approved once gives one citation ID space.

### Why sequential and not parallel subagents

1. `CLAUDE.md` permits **one** isolated Codex child (planning OR composition). Parallel
   generation needs a child pool, interleaved JSONL correlation and a PRD change.
2. Coherence. Scene 4 must know scene 3 ended with the axes on canvas and the focal object
   dimmed. Parallel scenes cannot see each other; sequential gets continuity for free.
3. The economics already shifted: the four-charter educational call moves from once per
   scene to once per project. On a ten-scene lesson that is already a large reduction.

Parallelism stays available as a later change that requires nothing here to be redone.

---

## 4. Bootstrap

Install the CLI.

```bash
npm install -g @fission-ai/openspec@latest
```

Initialize OpenSpec in the repository root. Creates `openspec/specs/`,
`openspec/changes/`, and tool instruction files.

```bash
openspec init --tools claude
```

Confirm the install and the resolved root.

```bash
openspec view
```

### Authority split — settle this before the first change

OpenSpec and the existing `CLAUDE.md` increment workflow are two spec systems. Agreed
split, to avoid maintaining two truths:

- An **OpenSpec change** owns the delta while it is in flight.
- On `openspec archive`, the delta is absorbed into `docs/prd.md` as FR/RE/EX/NFR text.
- `docs/implementation-ledger.md` continues to hold status and verification evidence.
- Divergences from the PRD still get a record under `docs/decisions/`.

---

## 5. Change ladder

Three tracks. **A** and **B** run in parallel and touch disjoint files. **J** joins them.

```
C (cleanup)  C1 remove templates   (do first, unblocks A1)

A (engine)   A0 spike -> A1 env -> A2 backend ------------------------------\
                                                                             >-- J1 charters -> J2 setting
B (planning) B0 decision -> B1 .tex -> B2 package -> B3 scenes ->           /
             B4 interview -> B5 continuity -> B6 staleness ----------------/
```

---

### C1 — Remove the template system

Run this first. It unblocks A1 by removing the `MANIM_VERSION` pins that would otherwise
break on the engine switch.

```bash
openspec new change remove-template-system --goal "Retire the project template library and the global reference template catalog, including their Manim-version-pinned descriptors, Tauri commands and planning inputs"
```

**Touches:** `template_library.rs` (665 lines), `reference_template_library.rs` (352 lines),
~8 Tauri commands in `lib.rs`, `template_validation.py`, template references in
`composer.py` and `charters/07-manim-scene-composer.md`, the Templates UI surface,
`schemas/template.schema.json` and `schemas/template-library.schema.json`.

**Retires:** FR-089, FR-090, FR-091, and the Templates portion of FR-092. Needs a decision
record under `docs/decisions/`.

**Done when:** no module references `MANIM_VERSION` through a template descriptor; the
`@reference:<templateId>` token path is gone from the planning composer.

---

### A0 — ManimGX spike (no OpenSpec change)

Throwaway. Do not write a spec for it. Its only job is to kill the track cheaply if
ManimGX cannot handle the content.

Four questions, in priority order:

1. **Math.** Run the math from `math_4_1_Les_Nombres_Réels.tex` through `m.MathTex`.
   ManimGX converts LaTeX to Typst; **LaTeX packages and `\def` are not converted**, and
   `\newcommand` is undocumented. Unknown commands produce a named error rather than
   silent corruption. **Gate: if the curriculum math does not typeset, stop the track here.**
2. **Coverage.** Port `examples/basic-circle/scene.py`. Record the percentage of constructs
   that survive.
3. **`inspect`.** Run `manimgx inspect` on a deliberately bad layout. Confirm it catches
   overlap and off-frame, and confirm the exit code.
4. **Typing.** Run `ty` against a scene with a misspelled keyword. Confirm it is caught
   statically — this is the replacement for `keyword_surface.py`.

Mitigating context for (1): the project `.tex` is a **retrieval source**, not something
rendered wholesale. BM25S extracts claims and formulas; what renders is the `MathTex`
strings the composer emits. Package support affects extraction fidelity more than render
fidelity.

Record the result in `docs/implementation-ledger.md` before starting A1.

---

### A1 — Per-engine runtime environment

```bash
openspec new change add-manimgx-runtime-environment --goal "Provision the managed Python runtime per engine under runtime/envs/<engineId>, with manimgx as the only provisioned engine and manim-ce reserved as an unprovisioned slot for a future setting"
```

**Touches:** `python_runtime.rs` (`managed_python`, `candidates`, `RUNTIME_PACKAGES`,
`REQUIRED_MODULES`, `MANIM_VERSION` -> `ENGINE_ID`/`ENGINE_VERSION`, the setup stepper
events), `dependency_check.py` (drop the LaTeX probe, swap the Manim probe),
`agent_manager.rs:604` interpreter resolution.

**Done when:** a clean machine provisions `runtime/envs/manimgx/` only, with no ManimCE and
no LaTeX distribution, and the setup stepper reports it accurately.

---

### A2 — ManimGX render backend and static gate

```bash
openspec new change add-manimgx-render-backend --goal "Render and export through the manimgx CLI with engine identity in the preview cache key, and replace the runtime keyword-surface probe with ManimGX static types checked by ty"
```

**Touches:** `engine.py:239` `build_manim_command` (argv, `-r`/`--fps` instead of
`-ql`/`-qh`), `engine.py:450` cache identity, `engine.py:296` error-string mapping,
`static_gate.py` (type stage mypy -> ty; `TEMPLATE_IMPORT_ALLOWLIST`, import-origin and
warmup-probe strings move from `manim` to `manimgx`), **delete `keyword_surface.py`** and
`test_keyword_surface.py`.

**Why the surface is deleted, not ported:** `keyword_surface.py` admits only classes that
raise `TypeError` on an unknown keyword. ManimGX documents the opposite — *"most mobjects
and animations silently ignore keywords they don't accept"* — so the probe would admit
nothing and produce an empty surface. ManimGX ships static types instead, so the checker
covers unknown names, unsupported keywords and wrong argument types before render. This is
a net reduction in code, and it retires the `logging.getLogger("manim")` muting at
`keyword_surface.py:450` along with the stdout-corruption hazard behind it.

**Done when:** a scene renders end to end through ManimGX at 480p preview and at export
resolution; `ty` blocks a misspelled keyword before the render queue is reached.

---

### B0 — Amend Decision 0003

```bash
openspec new change amend-planning-scope-decision --goal "Record the decision to re-scope the five educational artifacts and the educational gate from task scope to project scope, superseding Decision 0003 on stage ownership and gate placement"
```

Documentation only. **Blocks B2.** Without it the rest of track B is unmergeable by the
repository's own rules.

---

### B1 — Project-scoped optional LaTeX source

```bash
openspec new change add-project-scoped-latex-source --goal "Attach and approve the curriculum LaTeX source at project creation instead of per scene task, optional and skippable, with one project-wide citation ID space"
```

**Touches:** `latex_source.rs` (already does checksum, verify and the 2 MB cap — it just
needs to hang off the project record), `project_manager.rs:172` `latex_source_ref` moves
from the task request to the project record, `project.schema.json`,
`scene-task.schema.json`, project-creation UI.

**Pattern to copy:** FR-108. Offered at creation, skippable, completable later, hashed copy
into project-owned storage, frontend never retains the original path.

**Quality floor to specify:** without a `.tex` every claim cites `SRC_PROMPT`. Today a weak
prompt-only plan damages one scene; project-scoped it damages every scene in the project.
Require **either** an attached `.tex` **or** a completed project interview before the
project educational gate can be approved.

---

### B2 — Project educational package

The largest change in the ladder.

```bash
openspec new change add-project-educational-package --goal "Bootstrap intent-brief, source-pack, knowledge-map, curriculum and math-dossier once per project behind a single project educational gate, reused by every scene task"
```

**Touches:** `sol.py` (`build_checkpoint_prompt`, the artifact chain, `project_manim_version`
and `stamp_scene_spec_manim_version` at 1006/1016/1198), charters 01-04 and their manifest
hashes, the five artifact schemas, `planning-artifact.schema.json`, Rust revision and gate
persistence in `project_manager.rs`.

**Done when:** a second scene in the same project consumes the approved project package
without re-running charters 01-04.

---

### B3 — Curriculum emits the scene breakdown

```bash
openspec new change add-curriculum-scene-breakdown --goal "Let the approved project curriculum emit the ordered scene list and allocate the agreed project duration across scenes"
```

**Touches:** `charters/03-curriculum-architect.md`, `curriculum.schema.json`, scene-task
creation in `project_manager.rs`.

**Watch:** `durationSeconds` is frozen per task at 5-60 seconds today. A project total
exceeds that. Every validator asserting the 5-60 range needs auditing. Charter 03 already
has a known weakness making acts sum to the target duration; a larger budget split across
more scenes makes that harder, not easier.

---

### B4 — Split the interview

```bash
openspec new change add-project-scoped-interview --goal "Split the plan-mode interview into a project-level educational interview and a per-scene production interview"
```

**Touches:** `build_interview_prompt` in `sol.py`, `planning-interview.schema.json`,
`PLANNING_PROMPT_VERSION`.

**Split:** `intent` + total duration + lesson arc + scope-out go to the project interview.
`phases`, `areas`, `motion-lifecycle` stay per scene.

---

### B5 — Scene continuity contract

```bash
openspec new change add-scene-continuity-contract --goal "Carry entry and exit canvas state between consecutive scenes so storyboards compose into one continuous lesson"
```

**Touches:** `scene-spec.schema.json` (`entryState` / `exitState` fields),
`charters/05-visual-language-director.md`, `charters/06-scene-specification-composer.md`.

Fields on an existing artifact, not a ninth artifact — stays inside Decision 0003.

Without this, project-scoping fixes the pedagogy and still cuts hard between every scene.

---

### B6 — Lineage-scoped staleness

Ships last. **Sketch its `design.md` first**, before B2.

```bash
openspec new change add-lineage-scoped-staleness --goal "Scope gate revocation and staleness to the edited act's descendants instead of every scene in the project"
```

**The problem:** project curriculum act 9 is edited; scenes 1-8 were approved against the
unedited curriculum. Blanket revocation is correct and unusable at twelve scenes. Lineage
revocation is usable but requires every scene-spec to record which acts it descends from —
**a field that must exist from B2, not be bolted on here.** That dependency is why the
design is written early even though the change ships late.

Write the design file by hand at `openspec/changes/add-lineage-scoped-staleness/design.md`
as soon as B2 starts, then:

```bash
openspec validate add-lineage-scoped-staleness --strict
```

---

### J1 — ManimGX charters

Runs after A2 and B5. This is the single charter rewrite the whole ordering exists to
protect.

```bash
openspec new change rewrite-charters-for-manimgx --goal "Rewrite charters 05, 06 and 07 for project-scoped planning and ManimGX semantics, and re-hash the charter and composer manifests"
```

**ManimGX semantics the charters must encode** — these are behavioural, not renames:

- `.animate` applies its method calls **when the animation starts**, not when created
- inside a `Succession`, each `.animate` starts where the previous one ended
- simultaneous animations on the same mobject **add** their movements
- rotation moves the mobject as one rigid piece about one point
- updaters receive exact elapsed time and run frame-rate independently
- `MovingCameraScene` -> `Scene`; `ApplyMethod`/`ScaleInPlace`/`FadeToColor` -> `.animate`;
  `arrange_submobjects` -> `arrange`; `PGroup` -> `Group`; `get_edge_center(UP)` -> `get_top()`
- 9:16 frame is 8 units **wide** and ~14.2 high, where ManimCE gives 4.5 wide
- `self.say(...)` replaces the voiceover context manager
- `next_section()` replaces `next_slide()`; `add_subcaption` writes subtitle files

Charter 05's motion recipes (continuous tracing, parameter morphing, progressive
accumulation, field reconfiguration, object transfer, cause-effect transformation) were
written against ManimCE timing and need re-grounding. **This is where animation quality is
won or lost.**

**Also in this change:** move the API surface *out* of charter prose. Index
`https://manimgx.academa.ai/llms-full.txt` (2.47 MB, roughly 600k tokens) with the existing
BM25S retrieval from Phase 5A.1 and serve the composer per-scene API slices as retrieved
evidence. Charters keep pedagogy and technique; API facts come from the index. This is
version-pinnable, citable in the existing evidence model, and a stronger anti-hallucination
measure than a class list in Markdown.

---

### J2 — Engine selection setting (deferred)

Not part of this migration. Recorded so the directory shape is not re-litigated later.

```bash
openspec new change add-engine-selection-setting --goal "Expose engine selection in settings, provision the manim-ce environment on demand and surface the GPL-3 notice for the manimgx wheel"
```

---

## 6. Per-change working loop

For each change id, in order:

Show what artifact is expected next.

```bash
openspec status --change <change-id>
```

Print the instructions for producing it.

```bash
openspec instructions artifact --change <change-id>
```

Write `proposal.md`, `tasks.md`, `specs/` deltas, and `design.md` where the *how* is
contested (B2 and B6 at minimum). Delta headers are
`## ADDED Requirements` / `## MODIFIED Requirements` / `## REMOVED Requirements`, each with
`### Requirement: <name>` and `#### Scenario: <name>` using WHEN/THEN bullets.

Validate strictly. Nothing proceeds on a failing validate.

```bash
openspec validate <change-id> --strict
```

Review the requirement diff before implementing.

```bash
openspec show <change-id> --diff
```

Implement, then absorb the delta into `docs/prd.md`, update
`docs/implementation-ledger.md` with evidence, and archive.

```bash
openspec archive <change-id>
```

### Housekeeping

List in-flight changes.

```bash
openspec list --changes
```

Validate everything and report only findings.

```bash
openspec validate --all --strict --report findings
```

One-screen dashboard.

```bash
openspec view
```

---

## 7. Risk register

| Risk | Likelihood | Mitigation |
|---|---|---|
| Curriculum `.tex` math does not convert to Typst | medium | A0 spike gate 1. Kills the track cheaply if true |
| GPL-3 wheel in the shipped installer | certain | Settle the licensing position before A1 |
| Staleness blast radius unusable at scale | high | B6 design written before B2 so the lineage field exists early |
| Project gate too heavy to review honestly | high | Needs partial approval or per-act revise, or users will rubber-stamp it |
| Codex context limit on project-scoped educational call | medium | Retrieval excerpt cap is 24k characters today; BM25S becomes load-bearing |
| Charter 03 duration arithmetic degrades | medium | Already a known weakness; larger budgets make it worse. Watch in evals |
| Existing projects stop rendering | certain | Accepted. ManimCE is unprovisioned until J2. State it in the ledger |
| Migration of existing task-scoped artifacts | high | **Open question — decide in B2, not later** |
| No published list of unsupported ManimGX classes | medium | A0 spike gate 2 coverage pass is the only measurement available |

### Acceptance debt

The ledger currently shows Phase 5A.1, Phase 8 and Decisions 0026/0027/0029/0031/0032/0033
as *"Implemented locally; automatically verified; native acceptance pending."* The static
gate (Decision 0034) just entered the same state. This migration adds two more tracks on
top of that backlog. Consider closing native acceptance on at least Phase 8 and the static
gate before J1.

---

## 8. Open questions

1. **Licensing.** Is GPL-3.0-or-later acceptable for the distributed application? Blocks A1.
2. **Migration.** Do existing projects with task-scoped artifacts get migrated, or do the
   two shapes coexist? Decide in B2.
3. **Project gate granularity.** All-or-nothing, or per-act approval?
4. **`\newcommand`.** ManimGX documents `\def` and packages as unconverted but is silent on
   `\newcommand`. Measure in A0.
5. **`ty` as a dependency.** Does it join `RUNTIME_PACKAGES` in the ManimGX env, or ship
   separately? Decide in A2.
6. **Templates.** Confirmed removed. Any future replacement is a new change, not a restore.
