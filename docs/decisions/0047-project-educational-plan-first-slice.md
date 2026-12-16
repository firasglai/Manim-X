# 0047: The project educational plan, first slice of Decision 0035 (B2) as shipped

Date: 2026-11-18

Status: **Implemented locally; automatically verified; live and native acceptance pending.** Builds on [Decision 0035](0035-project-scoped-educational-planning.md), which fixed the target scope and left two questions to B2. This record answers them and lists exactly where the shipped slice stops short of 0035.

Affected requirements: FR-060, FR-062, FR-065, FR-075, FR-076, FR-078, FR-084 (pattern reused), FR-129 (new). No requirement is removed.

## What shipped

- One **project plan** per video: a task with `workflowMode: "project-education"` runs the existing interview and educational checkpoint (charters 01-04, one model call) for the whole video. Its `durationSeconds` is the total runtime (30 s to 30 min), not a scene duration.
- Approving it promotes the five artifacts (`intent-brief`, `source-pack`, `knowledge-map`, `curriculum`, `math-dossier`) to immutable project-scoped revisions under `planning/project-education/` and records `activeEducationPackage` on the project, exactly like `activeStyleCharter` (FR-084). No production checkpoint follows.
- A **scene task** created while a package is active carries `educationMode: "reuse"`. Its educational gate is born `approved`, it holds the package as authoritative external context, and it starts at its own interview (phases, areas, motion) or directly at its production review. It never runs charters 01-04 again.
- A scene's production approval freezes the project revisions it descends from together with its own storyboard and scene-spec (0035, "Gate placement").
- Every reuse scene-spec records `curriculumActs`, the `actNumber` of each approved curriculum act it teaches. The planner refuses a scene whose acts are missing or not in the approved curriculum. This is the lineage field 0035 required from B2 so that B6 needs no migration.

## The two questions 0035 left to B2

1. **Existing projects: coexistence.** A project with no `activeEducationPackage` behaves exactly as before: every scene task still plans its own educational artifacts and gate. Nothing on disk is migrated, so no approved immutable revision is touched. The cost, two scope regimes in the code, is accepted and is bounded by one branch (`educationMode`).
2. **Gate granularity: all-or-nothing, with a documented reviewability argument.** The project gate approves the whole package at once. Mitigations that make that reviewable rather than rubber-stamped: the review card shows each of the five artifacts separately through the existing artifact inspector; the optional plan-mode interview runs first; a scene is a 5-60 second unit, so a wrong project plan is visible in the first scene's production review; and replacing the plan never rewrites an approved scene. Per-act approval stays the candidate if live use shows the single approval is too heavy.

## Deliberate limits of this slice

- **Replacing a plan does not revoke scenes.** A new project plan changes the package used by scenes created *after* it. Scenes already planned keep the exact revisions they were approved against (their task copy is verified against the immutable project revision on every use). Cross-boundary staleness and lineage-scoped revocation remain B6.
- **Charters 01-04 and their manifest hashes are unchanged.** Whole-video behavior is carried by prompt rules (`phase5-v12-project-plan`), not charter prose. If live evaluation shows the charters need project-scope wording, that edit re-hashes the manifest as a separate change.
- **B1 is not done.** A `.tex` source can still be attached, but only to the project plan; scene chats reuse the plan's approved sources and reject a new attachment. It is still stored per task, not on the project record.
- **B3 is not done.** The curriculum does not emit the scene list or allocate duration; the user creates scenes and each plans which acts it covers.

Follow-through on 2026-12-16: [Decision 0059](0059-project-scene-suggestions-and-interview-layout.md) implements the bounded B3 slice: ordered scene suggestions and duration allocation inside curriculum, source-outline assignment/omission visibility, and individual host-resolved Build scene actions. The statement above records the original 0047 delivery boundary; existing timelines and scenes are still not automatically rewritten.
- **B4 is partly done.** The interview prompt is scoped (project: audience, objectives, lesson arc; scene: phases, areas, motion). The interview schema is unchanged.
- No new artifact type, no change to the eight-type freeze or to the specialist capability limits.

## Follow-up: editable plan, LaTeX interview, legacy chat removed

- **The plan is editable at any time.** A chat message on an approved (or waiting) project plan regenerates the five artifacts from the plan's own previous revision and the new answers, and waits for approval. The active package and every existing scene stay untouched until then; approval writes new immutable revisions (same artifact IDs, higher revisions) and only scenes created afterwards inherit them. A failed or cancelled revision leaves the approved plan intact. The source pack gets a new revision pointing at the revised intent brief so the chain stays valid.
- **LaTeX informs the conversation.** The interview prompt now receives the frozen retrieval excerpts of the attached `.tex`, so its questions are about what the source does not settle. The `.tex` is attached when the plan is started; replacing the source means starting a new plan.
- **A project plan never carries the project theme**, so revising it cannot invalidate a theme.
- **Legacy project planning is removed from the UI** (sidebar row, read-only viewer, copy-prompt action). The on-disk files and read commands remain, so nothing recorded is lost.

## Evidence

`cargo test` (145 + the new `project_plan_activates_one_educational_package_that_scene_tasks_reuse`), `cargo clippy -D warnings`, pytest including prompt-scope and lineage tests, Vitest including project-plan composer, approval, reuse card and sidebar row tests. Live model quality of the whole-video plan is not yet evaluated.
