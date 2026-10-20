# Amend the planning-scope decision

Implements ladder change **B0** of `OPENSPEC_MANIMGX.md` §8. Blocked by nothing. **Blocks B2**
(`add-project-educational-package`) and, through it, every later change on track B.

Documentation only. No code, no schema, no charter text changes here.

## Why

Decision 0003 froze two things: the set of planning artifact types, and *who owns which stage and
where the gates sit*. Track B keeps the first freeze and breaks the second: the five educational
artifacts (`intent-brief`, `source-pack`, `knowledge-map`, `curriculum`, `math-dossier`) and the
educational gate move from task scope to project scope, approved once per project instead of once
per scene. By the repository's own rules — `CLAUDE.md` step 5, `AGENTS.md` step 6 — a divergence
from a recorded decision needs a record before the diverging code can merge. Without this change,
B2 through B6 are unmergeable.

The re-scope is not a preference. Charter 04's mandate is stable symbol identities, and today that
stability is guaranteed inside one 5–60 second scene and nowhere else: scene 1's `x` and scene 9's
`x` are independently invented, as are citation IDs and the teaching arc. On a multi-scene lesson
that is a defect.

## What Changes

- A new record under `docs/decisions/` supersedes Decision 0003 **on stage ownership and gate
  placement only**, and states explicitly that 0003's freeze on artifact *types* still holds: five
  artifacts promote to project scope, `storyboard` and `scene-spec` stay scene-scoped, `style-charter`
  is already project-scoped under FR-084, and **no ninth artifact is added**.
- The record fixes the post-amendment stage ownership: charters 01–04 run once per project behind one
  project educational gate; charters 05–06 run once per scene behind a per-scene production gate.
- The record fixes what an approval freezes at each scope: the project educational gate freezes the
  exact revisions of the five project artifacts; the per-scene production gate freezes the scene's
  storyboard and scene-spec revisions plus the project revisions they descend from.
- The record states the two open questions B2 must answer and forbids deferring them past B2:
  whether existing projects carrying task-scoped artifacts are migrated or coexist, and whether the
  project gate is all-or-nothing or per-act.
- The record requires the scene-spec lineage field — which curriculum acts a scene descends from —
  to exist from B2 rather than arrive with B6, because adding it later is a data migration.
- `docs/implementation-ledger.md` cites the new record.
- `docs/prd.md` is **not** edited by this change. The PRD text that encodes task-scoped educational
  stages changes when B2 archives, per the authority split; amending it here would describe
  behaviour no code implements.

## Capabilities

### New Capabilities

None. This change records a decision; it changes no observable product behaviour. `.openspec.yaml`
sets `skip_specs: true`.

### Modified Capabilities

None.

## Impact

**PRD requirements the recorded decision will later re-scope** (named here so B2 inherits the list,
edited there, not here): FR-060 and FR-062 (artifact revisions and upstream lineage), FR-065 (the
educational gate's required approvals), FR-067 and FR-079 (staleness propagation and gate
revocation across the new scope boundary), FR-075 and FR-078 (one task owns its artifact revisions),
and the charter responsibilities CH-01 through CH-06.

**Decisions.** Supersedes Decision 0003 in part. Does not touch 0002 (typed AI planning pipeline).
Cites FR-084's style-charter bootstrap and FR-108's optional soundtrack as the two shipped patterns
the re-scope copies rather than invents.

**Risk this change exists to contain.** A project-scoped gate reviews a whole lesson plan in one
approval. If it is too heavy to review honestly, users rubber-stamp it, and a weak project plan then
damages every scene instead of one. The record names that risk and assigns its mitigation to B2's
granularity question.
