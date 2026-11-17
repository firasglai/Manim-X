# 0035: Project-scoped educational planning, amending Decision 0003 on stage ownership and gate placement

Date: 2026-10-20

Status: **Recorded, not implemented.** This record fixes the target scope of every planning artifact and gate. No code, schema, charter or PRD text changes with it. The implementing change is **B2** (`add-project-educational-package`) of the ManimGX migration ladder in `OPENSPEC_MANIMGX.md` §8; B2 is unmergeable by `CLAUDE.md` step 5 and `AGENTS.md` step 6 until this record exists, which is the whole reason it lands separately and first.

Affected requirements: FR-060 and FR-062 (typed artifact revisions and recorded upstream lineage), FR-065 (the educational gate's required approvals), FR-067 and FR-079 (staleness propagation and gate revocation across a dependency edge that now crosses the project/scene boundary), FR-075 and FR-078 (one task owns its immutable artifact revisions), and the charter responsibilities CH-01 through CH-06. None of those are amended here; they are amended in B2, and are named so that B2 inherits the list rather than rediscovering it.

Amends: **Decision 0003**, in part — its claims about stage ownership and gate placement only.

## Context

Decision 0003 froze two separate things, and this record separates them.

The first freeze is the **set of planning artifact types**: eight typed artifacts produced by six ordered specialist charters. That freeze holds. No ninth artifact is added by this record or by any change on track B.

The second freeze is **who owns which stage and where the gates sit**. Today every artifact is task-scoped, and one task is one scene of 5–60 seconds (FR-075, FR-076). That means charters 01–04 run once per scene and the educational gate is approved once per scene. This record breaks that.

The reason is not economy, though the economy improves. Charter 04's mandate is stable symbol identities, and task scope guarantees that stability inside one 5–60 second scene and nowhere else: scene 1's `x` and scene 9's `x` are independently invented, as are the citation IDs assigned by the source pack and the teaching arc chosen by the curriculum. For a single-scene clip that is invisible. For a multi-scene lesson it is a defect — the same symbol means different things in consecutive scenes of one video.

Two shipped patterns already have the shape this record generalizes. **FR-084**: the style charter bootstraps on the first task without an active project style, production approval atomically activates that exact revision as the project theme, and later tasks reuse it and omit the artifact. **FR-108**: the optional project soundtrack is offered at project creation, is skippable, can be completed later, is copied into project-owned storage under a hash, and the frontend never retains the original path. The educational package copies the first; the optional `.tex` curriculum source (change B1) copies the second.

## Decision

### Artifact scope

| Artifact | Scope before | Scope after |
| --- | --- | --- |
| `intent-brief` | task | **project** |
| `source-pack` | task | **project** |
| `knowledge-map` | task | **project** |
| `curriculum` | task | **project**, and it emits the ordered scene list |
| `math-dossier` | task | **project** |
| `style-charter` | project (FR-084) | project, unchanged |
| `storyboard` | task | scene |
| `scene-spec` | task | scene |

Eight artifact types before, eight after. Five promote, two stay scene-scoped, one is already project-scoped. **No artifact type is added, removed, split or renamed**, so Decision 0003's freeze on artifact types is intact.

### Stage ownership

Charters 01–04 — Learning Intent & Source Curator, Knowledge Cartographer, Curriculum Architect, Math & Symbol Director — run **once per project**, in one Codex call, behind one project educational gate.

Charters 05–06 — Visual Language Director, Scene Specification Composer — run **once per scene**, reusing the approved project package and the active project style, behind a per-scene production gate.

Charter 07, the scene composer, is unchanged in ownership: one composition per scene.

The six-charter ordering, the manifest freeze over document version and hash, and the explicitly disabled capability list all survive from Decision 0003 unchanged. A specialist still cannot approve work, reach arbitrary files, use the network or a shell, execute tools, generate Manim code, select a provider or change project state.

### Gate placement, and what each gate freezes

**The project educational gate** is approved once per project. Approving it freezes the exact revisions of the five project-scoped artifacts: `intent-brief`, `source-pack`, `knowledge-map`, `curriculum`, `math-dossier`. It is the prerequisite for any scene's production checkpoint in that project.

**The per-scene production gate** is approved once per scene. Approving it freezes that scene's `storyboard` and `scene-spec` revisions **plus the project-scoped revisions they descend from** — the frozen set is not only the scene's own artifacts. Without that, a project artifact could be edited after a scene was approved against it and the scene's approval would claim currency it does not have.

Stating the frozen revision set at each gate, rather than only the gate's position, is deliberate: FR-067 and FR-079 revoke gates and mark artifacts stale along dependency edges, and after this re-scope some of those edges cross the project/scene boundary. A gate whose frozen set is unstated cannot have its revocation behaviour specified.

### Mandatory from B2: the scene-spec lineage field

Every `scene-spec` revision must record **which curriculum acts it descends from**. This field is a condition of B2, not of B6.

B6 (`add-lineage-scoped-staleness`) scopes gate revocation to an edited act's descendants instead of every scene in the project, and it cannot do that without the lineage field. If the field arrives with B6, every `scene-spec` written by B2 through B5 needs migrating. Requiring it from B2 costs one field in a schema that is being edited anyway; deferring it costs a data migration. B6's design is therefore to be sketched before B2 starts, so the field's shape is known when B2 writes it.

### Two questions B2 must answer

Both change B2's specs and task breakdown, so neither may be deferred past B2.

1. **Existing projects.** Projects on disk carry task-scoped educational artifacts. Are they migrated to project scope, or do the two shapes coexist? A migration touches immutable approved revisions, which is the most sensitive data this application stores; coexistence means two artifact-scope regimes in one codebase indefinitely.
2. **Project gate granularity.** Is the project educational gate all-or-nothing, or is approval per curriculum act with per-act revise?

### The risk this record names

A project-scoped educational gate asks the user to approve a whole lesson plan in one decision, where before it asked about one 5–60 second scene. If that review is too heavy to perform honestly, users will rubber-stamp it — and a rubber-stamped project plan damages every scene in the project instead of one. B1 already requires either an attached `.tex` or a completed project interview before the gate can be approved, which raises the floor on input quality. It does not address review burden. Mitigation for that is assigned to B2's granularity answer above: per-act approval with per-act revise is the candidate, and B2 must either adopt it or record why all-or-nothing is reviewable.

## Consequences

The four-charter educational call moves from once per scene to once per project, which is a large reduction on a multi-scene lesson, but the per-call context grows: one project package covers the whole video. The retrieval excerpt cap is 24k characters today, which makes BM25S retrieval load-bearing for the project-scoped call rather than an enhancement.

The curriculum gains a second responsibility in B3 — emitting the ordered scene list and allocating the agreed project duration across scenes. `durationSeconds` is frozen per task at 5–60 seconds (FR-076); a project total exceeds that, so every validator asserting the 5–60 range needs auditing when B3 lands. Charter 03 already has a known weakness making acts sum to the target duration, and a larger budget split across more scenes makes it harder rather than easier.

Scene continuity is a separate change (B5): `entryState` / `exitState` fields on the existing `scene-spec`, not a ninth artifact. Without it, project-scoping fixes the pedagogy and the video still cuts hard between every scene.

## Alternatives considered

**Edit Decision 0003 in place.** Rejected. 0003 is `accepted`, shipped code was reviewed against it, and `docs/implementation-ledger.md` cites it as evidence for work that is genuinely done. Rewriting it would erase the reasoning and leave the new target scope recorded nowhere. 0003 instead carries one added line pointing here.

**Flip 0003 to `superseded` with no new record.** Rejected for the same reason: it marks the old decision dead without stating what replaces it.

**Keep task scope and share symbols through a convention in the charter prose.** Rejected. Nothing enforces a convention across independent Codex calls that cannot see each other's output; symbol identity would be a hope rather than a contract.

**Promote artifacts one at a time across several changes.** Rejected. A half-promoted chain — a project `curriculum` over a task-scoped `knowledge-map` — produces lineage that is silently incoherent, and every intermediate state would need its own staleness rules.
