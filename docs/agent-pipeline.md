# Agent pipeline

Working map of Educational Video Studio's specialist charters and live prompts. Use this file when you want to improve planning or composition **without guessing which layer to touch**.

Canonical product rules remain in [`prd.md`](prd.md) (CH-01–06, FR-060–074, FR-081, FR-092–093, FR-099–107, Section 22). This document extracts the current implementation so enhancement work can target the right contract.

**Do not treat this file as a second PRD.** If a prompt or charter change diverges from the PRD, add a decision record.

## How to use this file

Three layers can change independently:

| Layer | What it is | When to change it | What else must move |
| --- | --- | --- | --- |
| Charter Markdown | Specialist mission, quality bar, non-goals | Wording, pedagogy, visual grammar, composer technique | Increment `version` + SHA-256 in `charters/manifest.json` or `charters/scene-composer-manifest.json`. Offline rehearsal must still pass. |
| Prompt template | JSON stdin payload + numbered `rules` sent to the agent CLI | Hard constraints the model keeps missing (language, one scene, reuse style, no Manim in Phase 5) | Bump `PLANNING_PROMPT_VERSION` or `PROMPT_VERSION` (composer). Refresh live evals; old baselines stay historical. |
| Schema / validation | Artifact JSON, interview, code proposal | New fields, stricter structure, new motion recipes | Update `schemas/`, Python materializers, Rust persistence, tests. Do **not** silently add a ninth planning artifact. |

Charter wording may be revised through prompt engineering while **artifact types, stage ownership, gates and disabled capabilities stay frozen** (Decision 0003).

---

## Pipeline at a glance

One Create or planning-required Modify task:

```text
user prompt + category + language + duration
        │
        ▼
 [optional] Plan-mode interview     ← not a charter artifact
        │  frozen answers become authoritativeInterview
        ▼
 Checkpoint 1 — educational         ← charters 1–4, one Codex call
        intent-brief + source-pack + knowledge-map
        + curriculum + math-dossier
        │
        ▼
 Educational gate (human)           ← exact revisions + hashes
        │
        ▼
 Checkpoint 2 — production          ← charters 5–6, resume or fresh Codex
        style-charter? + storyboard + scene-spec
        │
        ▼
 Production gate (human)
        │
        ▼
 Phase 7 composer                   ← charter 07, separate Codex call
        scene-code-proposal (diff review, never auto-install)
        │
        ▼
 Isolated 480p Manim preview
        │
        ├── render failure  → bounded Sol/Terra repair (max 2)
        └── code-only follow-up → same composer, immutable plan + changeRequest
```

Code-only follow-ups skip interview and both planning checkpoints (Decision 0017). They still consume the **approved eight-artifact chain**.

Whole-project planning runs charters 01-04 once, then activates the approved educational package (Decision 0047). Decision [0059](decisions/0059-project-scene-suggestions-and-interview-layout.md) adds an ordered `curriculum.suggestedScenes` breakdown in that same call. Project chat shows count/runtime, section assignment and omissions, with Build scene actions enabled only for the exact approved package. Each action resolves host-owned curriculum IDs/revision/hash, starts or reopens a linked scene chat, and proceeds through the ordinary production/code reviews. Suggestion order does not silently reorder the existing timeline. Long interview questions and choices use the reusable `PlanningInterview` layout without changing question policy.

Architecture boundary: React → approved Tauri commands → persistent Python agent → one isolated Codex child **or** one isolated Manim subprocess. Scene code never executes inside the persistent agent.

---

## Models and adapters

| Role | Model IDs | Adapter | Sees pixels? | Writes project files? |
| --- | --- | --- | --- | --- |
| Planning + Manim source | `gpt-5.6-sol` (default), `gpt-5.6-terra` | Codex CLI, read-only sandbox, JSON output schema | No. Follow-up pins are timestamps only. | No. Rust commits schema-valid revisions. |

Effort is `low` / `medium` / `high`, default `medium`. Natural-language prompt text cannot override model or effort (FR-093). No model in the pipeline sees rendered pixels: the visual QA critic was retired by Decision 0032.

Default output language is **French**; older tasks without the field read as English (FR-099).

Current frozen prompt versions:

| Surface | Constant | Value | Source |
| --- | --- | --- | --- |
| Plan-mode interview + ordinary educational/legacy production | `PLANNING_PROMPT_VERSION` | `phase5-v13-project-preset` | `renderer/renderer_agent/planning/sol.py` |
| Whole-project education + scene breakdown | `PROJECT_PLAN_PROMPT_VERSION` | `phase5-v15-scene-suggestions` | `renderer/renderer_agent/planning/sol.py` |
| Native-storyboard Codex production | `NATIVE_STORYBOARD_PROMPT_VERSION` | `phase5-v14-native-storyboard` | `renderer/renderer_agent/planning/sol.py` |
| Manim composer | `PROMPT_VERSION` | `phase7-v22-neutral-style` | `renderer/renderer_agent/planning/composer.py` |
| HTML composer | `HTML_PROMPT_VERSION` | `phase7-v24-html-runtime` | `renderer/renderer_agent/planning/composer.py` |
| Live eval suite (historical) | `generatorPromptVersion` | `phase5-v3-single-scene` | `evals/phase5-prompt-suite.yaml` |

The live eval suite has **not** been refreshed to v11. v3 results are historical evidence only.

---

## Shared safety (every specialist)

Copied from the charter manifest. These are not enhancement knobs; they are the product boundary.

- No filesystem, network, shell, tools, provider selection, gate approval or Manim execution.
- Citations must resolve to the application-owned source pack.
- LaTeX is authoritative for claims, notation and equations. Prompt conflicts become `limitations`; they do not replace LaTeX.
- Phase 5 output that contains Manim/Python is rejected (`PHASE_7_OUTPUT_REJECTED`).
- Hidden chain-of-thought is never captured. Chat may show a sanitized lifecycle summary only (FR-081).

---

## Stage 0 — Plan-mode interview

**Not a ninth charter.** Application-owned input frozen before educational planning (Decision 0022, FR-081, FR-092).

| | |
| --- | --- |
| When | Default on for Create and planning-required Modify. Ignored for code-only follow-ups. Can be turned off for evals / power users. |
| Prompt builder | `build_interview_prompt` in `sol.py` |
| Output schema | `schemas/planning-interview.schema.json` |
| Caps | 6 questions, 2 rounds, topics `intent`, `phases`, `areas`, `motion-lifecycle` |
| Language | Questions written in `outputLanguage` |

The model is told to ask **only what the prompt and prior answers omitted**: audience, learning objective, what not to teach, phase count/names/durations, spatial area contents, motion recipe and object lifecycle. Empty `choices` is valid (open-ended). Status `ready_to_generate` with no new questions ends the interview. Frozen answers later appear as `authoritativeInterview` on the educational checkpoint.

### Enhance here when

- Sol invents audience, phases, areas or motion instead of asking.
- Questions are redundant with the user prompt, or miss spatial/motion decisions that later force generic scene-specs.
- French/English question wording is unnatural.
- Users cannot recover a bad interview without starting a new task (today: answers on the same task + one waiting-gate revise round).

Do **not** add interview fields that belong in the eight artifacts. Do **not** let interview answers skip either gate.

---

## Six pre-code specialists

Manifest: [`charters/manifest.json`](../charters/manifest.json). Offline assembler: `renderer_agent.planning.charters` (`modelCall: false`). Live Codex injects the matching charter Markdown into the checkpoint JSON (`build_checkpoint_prompt`).

Educational checkpoint sends charters 1–4 in one call. Production checkpoint sends charters 5–6. Targeted regeneration can request a single `stageId`.

### 1. Learning Intent & Source Curator

| | |
| --- | --- |
| File | `charters/01-learning-intent-source-curator.md` (manifest version 2) |
| Outputs | `intent-brief`, `source-pack` |
| Mission | Turn the request into a testable learning outcome and return the **application-owned** source inventory unchanged. |

**Hard contract:** source-pack content must be byte-for-byte equivalent to the prompt-plus-optional-LaTeX pack Rust already persisted as revision 1. The model must not summarize, rewrite, add or reorder entries. Rust reuses that revision instead of accepting an AI-authored pack.

Intent must make outcome, audience, prior knowledge, duration, scope-in and scope-out testable. Unknowns stay visible. Duration is the frozen task duration (5–60 seconds), not a guessed lesson length.

**Permitted context:** raw request, audience, project settings, authoritative source pack, optional frozen retrieval excerpts (max 24k characters).

### Enhance here when

- Intent is a paraphrase of the prompt rather than a testable outcome.
- Audience/prior knowledge is invented (the prompt already says: if omitted, assume beginner/general and **state that assumption**).
- Duration or language drifts from the task freeze (`durationSeconds`, `intent-brief.language` `en`/`fr`).
- Source-pack rewrite attempts appear in diagnostics (fix the rule, not the schema).

---

### 2. Knowledge Cartographer

| | |
| --- | --- |
| File | `charters/02-knowledge-cartographer.md` (version 2) |
| Output | `knowledge-map` |
| Mission | Work backward from the outcome to prerequisites, then pick the shortest honest teaching spine. |

The graph must be acyclic. Every non-assumed node explains why it is needed. Claims use approved citation IDs; unsupported claims stay explicitly unresolved. Excerpts only — no document search.

### Enhance here when

- Spine is a topic dump instead of a shortest path to the 5–60s scene.
- Assumed knowledge is too expert for the stated audience, or too shallow for the math dossier that follows.
- LaTeX excerpts are ignored; claims cite `SRC_PROMPT` only.
- Contradictory prompt vs LaTeX is silently “fixed” instead of recorded as a limitation.

---

### 3. Curriculum Architect

| | |
| --- | --- |
| File | `charters/03-curriculum-architect.md` (version 2) |
| Output | `curriculum` |
| Mission | Convert the spine into ordered learning acts where each act earns the next question. |

Each act introduces one primary idea. Prerequisites precede dependents. Total timing respects the intent. The final act demonstrates the core outcome.

For project scope, `phase5-v15-scene-suggestions` also requests one ordered suggested scene list with stable IDs, objectives, integer durations of 5-60 seconds, curriculum-act lineage and copied section locators. Scene durations sum exactly to the project runtime. Historical/per-scene curricula keep their old shape. The application computes section assignment/omission counts and marks sections supported only by outline context; headings are not proof of mathematical detail coverage. Outline metadata and retrieved excerpts share the 24,000-character source-context budget. Scene builds can retrieve focused excerpts from the same already approved source; Phase 7 still consumes approved planning rather than performing retrieval.

### Enhance here when

- Acts are slide titles, not learning transitions.
- Timing does not sum to `durationSeconds` (later production will fight this).
- The last act restates the topic instead of demonstrating the outcome.
- Curriculum invents claims that the math dossier then has to unsay.

This is a high-leverage pedagogical prompt: a weak curriculum produces decorative motion in stages 5–7.

---

### 4. Math & Symbol Director

| | |
| --- | --- |
| File | `charters/04-math-symbol-director.md` (version 2) |
| Output | `math-dossier` |
| Mission | Freeze claims, formulas, derivations, units, examples, misconceptions and **stable symbol identities**. |

Formulas are decomposed into addressable parts. Recurring symbols keep identities the storyboard and scene-spec must reuse. Unresolved mathematics is blocking, not guessed. This is the last educational artifact before the human educational gate.

### Enhance here when

- Symbol identities change between dossier, storyboard labels and `MathTex`.
- Derivations hide assumptions; misconceptions are missing.
- Units/domains are implicit, then Manim draws the wrong interval.
- The dossier restates curriculum prose instead of freezing notation.

Live evals score **concept coverage** and **prerequisite ordering** here more than visual flair.

---

### Educational gate (human)

Freezes exact revisions of the five artifacts above (FR-065). Editing any approved upstream artifact creates a new revision, revokes the gate and marks dependents stale. Specialists never approve their own work.

Plan-mode may revise a **waiting** draft by regenerating the affected suffix. It still cannot skip this gate.

---

### 5. Visual Language Director

| | |
| --- | --- |
| File | `charters/05-visual-language-director.md` (version 4) |
| Outputs | `style-charter` (bootstrap only) + `storyboard` |
| Prerequisite | Approved educational gate |
| Mission | Translate the approved educational package into a project-wide visual language and an ordered storyboard **without new educational claims**. |

**Bootstrap vs reuse (FR-084):**

- First task in a project with no active style: draft the style charter (eight typography roles, semantic colors, shape language, composition grammar, motion grammar, safe margins). Production approval activates that exact revision as the project theme.
- Later tasks: `styleMode: reuse`. The active style is authoritative. Production returns **only** storyboard + scene-spec. Omitting a new style-charter is required, not a missing-artifact failure.

**Motion direction (charter, not just schema):** prefer motion that exposes an approved relationship. Named recipes: continuous tracing, parameter morphing, projection mapping, progressive accumulation, field reconfiguration, object transfer, cause-effect transformation. Decorative movement, perpetual motion and simultaneous competing foci are prohibited. Every reveal ends in a readable hold.

**Composition:** one reusable layout per phase; background / guide / supporting / focal / annotation layers; old objects transform, persist, dim or leave before a new focus appears. Concise canvas copy — narration paragraphs are not headlines.

### Enhance here when

- Storyboard is a sequence of static cards instead of a relationship made visible.
- Bootstrap styles are generic (one font, rainbow palette, no stroke/fill hierarchy).
- Reuse-mode tasks try to replace the project theme.
- Shots do not cite educational artifacts; decorative choices are presented as evidence.
- Global reference templates are copied as educational content instead of motion/phase technique (FR-091).

Visual quality of the final video is usually lost **here**, then merely implemented in charter 06/07.

---

### 6. Scene Specification Composer

| | |
| --- | --- |
| File | `charters/06-scene-specification-composer.md` (version 5) |
| Output | `scene-spec` (exactly one, for `targetSceneId`) |
| Prerequisite | Educational gate; consumes style + storyboard |
| Mission | Resolve the storyboard into an implementation contract so Phase 7 invents **no product decisions**. |

Must include numbered phases, normalized 0..1 areas inside the style safe frame, phase-linked timeline, per-object `styleRole`, per-step `motionRecipe` + lifecycle (`enter` / `persist` / `transform` / `dim` / `remove`) + educational relationship, citations and **observable** acceptance checks.

Comparison rule: keep the principal subject focal; extra curves/equations/labels are supporting unless the style allows a second dominant comparison object. Timeline target lists name affected objects; they do not make every target dominant.

`runtimeCapabilities` is application-owned and always empty. No third-party plugin is available; a Physics scene is specified as hand-computed motion (Decision 0033). Declaring it does not install the plugin.

### Enhance here when

- Specs leave layout, color, motion or copy to “the code generator”.
- Area coordinates contradict geometry (half-plane, incidence, parallelism). The production prompt already prefers relative placement over contradictory fixed coordinates — this is a frequent live failure.
- Phase durations do not match `durationSeconds` within 0.1s.
- Acceptance checks are unobservable (“looks good”) instead of frame-checkable.
- A physical process is specified as a plugin call rather than as hand-computed motion.

---

### Production gate (human)

Freezes style (bootstrap), storyboard and the selected scene-spec (FR-066). Code generation is blocked until this gate points at current revisions (FR-068). Create appends the reserved scene only after this approval.

---

## Stage 7 — Manim Scene Composer / HTML Scene Composer

| | |
| --- | --- |
| File | `charters/07-manim-scene-composer.md` for Manim; `charters/08-html-scene-composer.md` for HTML |
| Manifest | `charters/scene-composer-manifest.json` (not in the six-charter manifest); HTML uses `htmlComposer` hash `a395211447a06122bac08941785115424a1b32b26bd9ad30ff47589a8236f3df` |
| Prompt builder | `build_scene_code_prompt` in `composer.py`; HTML branch `build_html_scene_code_prompt` |
| Output | One complete replacement source + summary + assumptions (`scene-code-proposal`); HTML proposals are schema version 3 with `language: html` and `API_HTML_` citations |
| Engine | Frozen on the task. Manim keeps the selected ManimGX/CE engine. HTML uses entry point `BEATS` and the pinned Papermorph runtime. |

The composer always receives the **entire approved eight-artifact chain**, accepted source + hash, duration, category, language, optional reference template, optional originating project template (ID/version/hash/source only).

### Three workflow modes (same charter, different rules)

1. **Full planning → first proposal.** Implement the phased spec as one branded scene: typography roles, semantic color, shape hierarchy, density, lifecycle, motion grammar. `ValueTracker` / updaters / `always_redraw` / traced paths when the recipe is continuous; clear updaters when the phase ends; hold completed states.
2. **Code-only follow-up.** Planning is immutable. Implement only `changeRequest` against `acceptedSource`. Smallest complete replacement. Optional `visualFocus`: at most two scene-local Preview timestamps. **No frames, no video, no extra Python sent to Sol/Terra** (Decision 0019).
3. **Render repair.** Frozen spec + structured render failure. Smallest correction. At most two proposals per root. Failure fingerprints and previous proposal hashes must not be repeated.

4. **Pre-proposal self-correction (Decision 0050).** Not a fourth prompt mode: when the offline validation (syntax, scene class, safety/import check, static gate) rejects the model's source, the same child is called again, at most twice, with `preProposalCorrection` (rejected source, issues, earlier hashes) and `staticFindings`. No render, no extra approval, and the render repair's quota is untouched (`repairAttempt` is not used). A repeated source fails as `DUPLICATE_CORRECTION_PROPOSAL`. Rejected sources of a failed task are kept in `rejected-proposal.json` (`schemas/rejected-scene-code.schema.json`); progress stage `auto-repair`. The user can then start a bounded manual retry of the same code checkpoint (`fix_rejected_scene_code`, IDs only, at most three per task): the host rebuilds `preProposalCorrection` (`origin: "manual"`, optional `userNote`) from its own copy of that file, the agent validates it, shows it to the first model call, applies the duplicate guard to the first reply and gives the job its own two automatic corrections. The result is an ordinary proposal awaiting review.

Learner-visible `Text` strings follow `outputLanguage`. `MathTex` for approved mathematics. No third-party plugin import, in any category.

### Enhance here when

- Code is a generic diagram that ignores style roles, layers or motion recipes (charter 05/06 may also be weak — check the spec first).
- Timing drifts from the phase plan; updaters leak across phases.
- Follow-ups redesign the lesson instead of the requested change.
- Pinned timestamps are ignored, or the model invents fine-grained timing it cannot see.
- Repairs repeat a previous hash or “fix” infrastructure failures (those are diagnostic-only).
- French titles lose accents; English leaks into a French task (or the reverse).
- Reference template educational claims override the approved dossier.

If the spec is decision-complete and the video is still generic, this charter and `composer.py` `rules` are the right lever. If the spec itself is a card sequence, go back to charters 05–06.

---

## What the live prompts actually contain

### Educational / production checkpoint (`build_checkpoint_prompt`)

Codex Checkpoint 2 uses the native storyboard transport by default (Decision [0058](decisions/0058-native-storyboard-production-transport.md)): top-level `storyboard.content` is a typed object; style-charter/scene-spec remain in the legacy `artifacts` array as `contentJson`. Nullable shot `formulaId` is normalized away when absent before canonical validation. One call still creates the same production artifacts, awaiting the same human gate. The agent-only `EVS_CODEX_NATIVE_STORYBOARD=0` switch restores the legacy route for new jobs. Targeted style/spec regeneration, educational planning, interviews and Claude keep their existing output contracts. Native production uses `phase5-v14-native-storyboard`; educational/interview prompts remain v13.

JSON on Codex stdin, not a chat transcript. Includes:

- Frozen charters (full Markdown) for the selected stage(s)
- Content-only JSON Schema contracts (not artifact envelopes)
- Task freeze: operation, style mode, category, language, duration, engine version, `targetSceneId`
- Authoritative artifacts already approved, allowed source entries, optional retrieval evidence, optional interview
- Optional global reference template (technique only)
- Numbered rules (the operational overlay on the charters)

Highest-signal rules to revise when the model misbehaves (do not duplicate them into a new charter unless the specialist mission itself changed):

- One focused scene, not a course
- Source-pack identity
- LaTeX wins; conflicts → limitations
- Bootstrap vs reuse style
- Eight typography roles + shape/composition/motion grammars
- Safe-frame area math: `safeMarginPercent/100` … `1 - safeMarginPercent/100`
- Focal vs supporting comparison targets
- `outputLanguage` even when the user wrote in another language
- `runtimeCapabilities` Physics-only
- Interview answers beat invented assumptions
- Storyboard seconds and timeline seconds each sum to duration within 0.1s
- Geometric constructions keep orientation/incidence; prefer relative placement

### Composer prompt (`build_scene_code_prompt`)

JSON including the full charter 07 Markdown, all eight approved artifacts, accepted source, `changeRequest` / `visualFocus` / `renderError` / `visualCritique` as applicable, and rules that force one scene class, theme-token colors, updater cleanup, language, and smallest-diff follow-ups/repairs.

### Interview prompt (`build_interview_prompt`)

JSON with topics, caps, current interview, and “do not emit any of the eight artifacts”.

---

## LaTeX evidence (feeds charters, not Phase 7)

Optional single UTF-8 `.tex` file, user-approved, application-owned source-pack revision 1, then BM25S Lucene retrieval (Decision 0013).

| Charter | How it should use excerpts |
| --- | --- |
| 1 | Keep the pack exact; derive intent from it |
| 2–4 | Knowledge, curriculum, notation, claims |
| 5–6 | Visual and scene fidelity to approved math |
| 7 | **No retrieval.** Only the approved scene-spec chain |

Enhancement here is retrieval quality (chunking, query, 12-hit cap, 24k context), not a new specialist. Embeddings/PDF/OCR remain deferred.

---

## Engine API evidence (feeds Phase 7, GX branch only)

Separate from the LaTeX evidence above and governed by Decision [0045](decisions/0045-engine-api-evidence-is-application-prepared-technical-provenance.md): the application, not the model, prepares bounded excerpts of the bundled ManimGX 0.1.1 documentation, and the composer cites them. Charters 1-6 never see it and the eight artifact types are unchanged.

| Step | Owner | Contract |
| --- | --- | --- |
| Resolve verified snapshot | Rust `engine_api.rs` | `resources/engine-api/manimgx/0.1.1`, `schemas/engine-api-snapshot.schema.json` |
| Freeze query inputs, prepare | Rust `api_evidence.rs` + agent `prepareApiRetrieval` | `api-retrieval-request/result.schema.json`; 60 s, one in flight |
| Rank | `planning/api_retrieval.py` | BM25S Lucene, positive scores, at most 12 blocks and 24,000 characters |
| Commit and freeze | Rust | v2 `retrieval-evidence.schema.json` under the task; `apiEvidenceRefs` |
| Revalidate, launch one child | `sol.py` | bundle bound into the execution record and invocation hash |
| Compose and cite | `composer.py` (`phase7-v25-gx-engine-guide`) | `apiCitations` (bundle, chunk, `API_MANIMGX_` ID) from the supplied context only |
| Verify | agent and Rust | v2 proposal schema branch; unknown, foreign, omitted or duplicate citations rejected |

Behavior worth knowing when tuning:

- The fixed-order query uses approved objectives, object types, motion resources, statically extracted engine identifiers from accepted source, and the operation text (repair failure text for repairs). There is no model query expansion.
- Retry or resume of one attempt reuses its frozen bundle; a repair or follow-up is a new attempt with its own query and bundle, and earlier bundles stay resolvable.
- Every GX prompt also carries `engineGuide`, the verified snapshot's own list of differences from ManimCE (Decision [0069](decisions/0069-engine-guide-and-retired-name-warnings.md)). It is not ranked, not citable and does not use the 24,000-character budget. A retired name that still slips through is reported as the warning `CODE_DEPRECATED_API`.
- The GX prompt replaces only the CE-only engine-fact sentences. The pedagogical prose and the hashed charter 07 text are unchanged, and **charter 07 still teaches ManimCE**: rewriting it is J1, the production gate. A direct A3 harness may exercise this plumbing with approved fixtures, never by disabling charter checks.
- Missing snapshot, engine mismatch, corrupt evidence, timeout or zero positive hits stop the attempt with a structured category (see [`architecture.md`](architecture.md)) and launch no composer; there is no fallback to a CE prompt.
- A positive score is not evidence that the API is covered, and a resolved citation is not evidence that the code is right. Retrieval quality is measured offline in `renderer/tests/test_api_acceptance_corpus.py`; correctness remains A2's static gate and the isolated render.
- Redistribution of the snapshot is pending owner confirmation (`manifest.json` `ownerConfirmation: pending`).

## HTML runtime API evidence (H3)

HTML tasks do not reuse ManimGX signatures. The host resolves `renderer/html_runtime/api-corpus`, the agent retrieves bounded excerpts, and the composer cites `API_HTML_` IDs from a v3 `html-runtime-api` bundle. Required symbols `boot`, `T`, `panel` and `tw` are reserved before launch. Missing, stale or over-budget evidence fails before the model child starts. Approval gates are unchanged. Contracts: [`html-composition.md`](html-composition.md).

## Chapter scope (H6)

A chapter's teaching plan reads that chapter's approved source and proposes scenes per lesson; it is the former whole-video plan with
the same educational gate. A scene task belongs to one lesson. The request carries `chapterContext`: the chapter title, each
lesson's permanent ID, title, exact section locator (section ID, source checksum and lines) and scene hints, and the same ID and
locator for the lesson the task serves. Titles may repeat and never identify a lesson. The other lessons are context, never a
request to generate their scenes. Planning and approval stop for a lesson whose source changed until it is planned again or marked as reviewed.
Reading and comparing sections (`readChapterSource`, `compareChapterSources`) uses no model. Contract: [Chapters and lessons](chapters.md).

## Exercise content (H5)

Exercise writing is a separate job, not a scene stage. Charter 09 (`h5-v1-exercise-content`) receives the selected LaTeX blocks, or the approved plan and scene titles when the source has no exercise block, plus the teacher's instruction and any current version. It returns question data only. The application checks every answer key and allows one automatic correction. Remaining key problems go to the teacher as named issues; a citation of a block that was not supplied, or the wrong language, fails the job. Nothing is built before approval. Contracts: [`interactive-exercises.md`](interactive-exercises.md), [`exercise-grading.md`](exercise-grading.md).

---

## Evaluation vs prompt quality

| Suite | What it proves | What it does not prove |
| --- | --- | --- |
| 12 frozen JSONL charter cases | Manifest hashes, schemas, citations, ordering, gates, disabled capabilities | Semantic teaching or visual quality |
| `evals/phase5-prompt-suite.yaml` | Opt-in live smoke/release cases; binary gates must equal 1 | Current v11 wording (suite still pinned to v3) |
| Sol judge `phase5-judge-v1` | Concept coverage, prerequisite order, visual feasibility, narrative alignment | Motion grammar, French copy, branded look |
| Native Preview | What the learner actually sees | Fine-grained timing |

Release bars (PRD 22.3): binary checks = 1; subjective average ≥ 0.80; no category < 0.60; no unapproved frozen-case regression > 0.10.

**Highest-priority process enhancement:** refresh the live suite and baselines from `phase5-v3-single-scene` to `phase5-v12-project-plan` (and composer to `phase7-v10-pinned-follow-up`) before treating new charter wording as release evidence.

---

## Suggested enhancement order

Work top-down. A later stage cannot honestly fix an earlier missing decision.

1. **Interview (Stage 0)** — stop invented assumptions; get phase/area/motion answers that charters 5–6 can use.
2. **Curriculum + math dossier (3–4)** — shortest spine, stable symbols, duration-honest acts. This is pedagogy.
3. **Visual language + storyboard (5)** — named motion recipes, layer order, readable holds, brandable style. This is look and teaching motion.
4. **Scene-spec (6)** — no leftover product decisions; consistent geometry; observable acceptance checks.
5. **Composer rules (7)** — implement the spec with Manim 0.22.0 technique; smallest follow-up/repair diffs.
7. **Eval refresh** — otherwise you cannot tell whether a prompt change helped.

When editing:

1. Change the charter Markdown **or** the Python `rules`, not both with different intent.
2. Bump the matching version/hash or `promptTemplateVersion`.
3. Run `.venv\Scripts\python.exe -m renderer_agent.planning.charters evaluate` (always) and the relevant `test_sol_planning.py` / `test_scene_composer.py`.
4. Record the new prompt version in [`implementation-ledger.md`](implementation-ledger.md). Keep old live results labeled historical.

---

## File index

| Path | Role |
| --- | --- |
| `charters/01`–`06-*.md` | Six specialist contracts |
| `charters/07-manim-scene-composer.md` | Manim code-proposal contract |
| `charters/08-html-scene-composer.md` | HTML code-proposal contract |
| `charters/manifest.json` | Order, hashes, disabled capabilities |
| `charters/scene-composer-manifest.json` | Manim composer hash + `phase7-v22-neutral-style`; HTML `htmlComposer` + `phase7-v24-html-runtime` |
| `charters/README.md` | Offline rehearsal vs live quality |
| `renderer/renderer_agent/planning/sol.py` | Interview + checkpoint prompts, Codex launch |
| `renderer/renderer_agent/planning/composer.py` | Phase 7 prompt + proposal materialization |
| `renderer/renderer_agent/planning/api_retrieval.py` | Local ManimGX API snapshot parsing, BM25S index, v2 evidence |
| `renderer/renderer_agent/planning/charters.py` | Zero-model stage-request assembler |
| `schemas/*.schema.json` | Artifact, interview, proposal, critique contracts |
| `evals/phase5-prompt-suite.yaml` | Live cases (currently historical v3) |
| [`architecture.md`](architecture.md) | Process and isolation boundary |
| Decisions 0002, 0003, 0005, 0006, 0013, 0015, 0017, 0018, 0019, 0022 | Why the stages split this way |
