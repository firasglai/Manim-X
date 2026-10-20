# Design

## Context

See `proposal.md` — Why. The constraint that shapes this change is procedural rather than
technical: `docs/decisions/` is an append-only numbered series (0001–0034 exist; 0034 is the
pre-render static validation gate), and two downstream systems read it — `CLAUDE.md` step 5 and
`AGENTS.md` step 6 require a record for any PRD divergence, and `docs/implementation-ledger.md`
cites records as evidence. Decision 0003 is `accepted`, not `superseded`, and three of its claims
are load-bearing for code that ships today: the six-charter ordering, the manifest freeze, and the
forbidden-capability list. Only its stage-ownership and gate-placement claims are being amended.

## Goals / Non-Goals

**Goals:**

- One record, numbered `0035`, that an implementer of B2 can read alone and know the target scope
  of every planning artifact and gate.
- Partial supersession that is unambiguous about which of 0003's claims survive, so a later reader
  does not assume the whole record is dead.
- Carry the two B2-blocking questions and the lineage-field requirement into the record, so they
  cannot be lost between B0 and B2.

**Non-Goals:**

- Editing `docs/prd.md`. The PRD absorbs the delta when B2 archives.
- Editing any charter, schema or manifest hash. Charters 01–04 change in B2; 05–07 in J1.
- Rewriting Decision 0003. It is amended by reference, not edited in place beyond a status line.
- Deciding the migration strategy or gate granularity. The record names them as B2's to answer.

## Decisions

**A new record that partially supersedes, rather than editing 0003 in place.** Editing 0003 would
rewrite history that shipped code was reviewed against, and the ledger cites 0003 as evidence for
work that is genuinely done. Alternative rejected: a status flip on 0003 to `superseded` with no
new record — that loses the reasoning and leaves no target scope written anywhere. What 0003 gets
is one added line pointing at 0035, nothing more.

**Scope is stated per artifact, as a table, not as prose.** Track B's whole risk is an artifact
whose scope is ambiguous at implementation time: a `curriculum` half-promoted to project scope
while `knowledge-map` stays per task produces silently incoherent lineage. A table of the eight
artifact types with a single scope column each makes an omission visible. Alternative rejected:
describing the new pipeline narratively — `OPENSPEC_MANIMGX.md` §5.2 already does that, and prose
is where an artifact gets forgotten.

**The record states what each gate freezes, not only where it sits.** Gate placement alone is
insufficient: FR-067 and FR-079 revoke gates and mark artifacts stale across a dependency edge,
and after the re-scope some of those edges cross the project/scene boundary. A gate whose frozen
revision set is unstated cannot have its revocation behaviour specified in B2.

**The lineage field is required by this record, not just recommended.** B6 scopes staleness to an
edited act's descendants, which requires every scene-spec to record which curriculum acts it
descends from. Introducing that field in B6 means migrating scene-specs that B2 through B5 already
wrote. Making it a condition of B2 in the decision record is the cheapest enforcement available at
this point.

## Risks / Trade-offs

- **The record describes a pipeline no code implements yet, for as long as B2 takes.** → The record
  carries an explicit status line saying the target state is not implemented and naming B2 as the
  implementing change; the ledger entry says the same.
- **A partial supersession is easy to misread as total.** → 0035 names the surviving 0003 claims
  explicitly, and 0003's added line says "amended in part by 0035 (stage ownership and gate
  placement)" rather than "superseded".
- **Recording a decision creates the appearance of progress on track B.** → The ledger entry states
  that B0 is documentation only with no verification evidence beyond the record existing.

## Migration Plan

None. No code, data or user-visible state changes. Rollback is deleting the record and its ledger
line.

## Open Questions

None. The two genuine unknowns — existing-project migration and gate granularity — are assigned to
B2 by the record itself rather than left open here, because both change B2's specs and task
breakdown and neither changes this change's.
