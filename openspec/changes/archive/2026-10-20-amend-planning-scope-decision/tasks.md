# Tasks

## 1. Write the decision record

- [x] 1.1 Confirm `0035` is the next free number by listing `docs/decisions/` and verify no
      `0035-*.md` exists and that `0034-pre-render-static-validation-gate.md` is the highest
- [x] 1.2 Create `docs/decisions/0035-project-scoped-educational-planning.md` with the repository's
      record header (`Date`, `Status`, `Affected requirements`) matching the shape used by
      `0034-pre-render-static-validation-gate.md`, whose status is itself a not-yet-implemented
      statement rather than the word `accepted`; verify the header fields and their order match
- [x] 1.3 In the Context section, state that Decision 0003 froze both artifact types and stage
      ownership, and that only the latter is amended; verify the section names FR-060, FR-062,
      FR-065, FR-067, FR-075, FR-078, FR-079 and CH-01 through CH-06 as the requirements the target
      state will re-scope
- [x] 1.4 In the Decision section, record the eight-row artifact scope table (`intent-brief`,
      `source-pack`, `knowledge-map`, `curriculum`, `math-dossier` → project; `storyboard`,
      `scene-spec` → scene; `style-charter` → project, already so under FR-084), and verify the
      table lists exactly eight artifact types and adds none
- [x] 1.5 Record gate placement and what each gate freezes: one project educational gate freezing
      the five project artifact revisions, one per-scene production gate freezing that scene's
      storyboard and scene-spec revisions plus the project revisions they descend from; verify both
      gates' frozen revision sets are stated, not only their position
- [x] 1.6 Record the mandatory scene-spec lineage field (which curriculum acts a scene descends
      from) as a condition of B2, and verify the record states why it cannot wait for B6
- [x] 1.7 Record the two questions B2 must answer — existing-project migration versus coexistence,
      and all-or-nothing versus per-act project gate approval — and verify each is marked as B2's to
      resolve rather than left open in this record
- [x] 1.8 Record the named risk that a project-scoped gate is too heavy to review honestly, with its
      mitigation assigned to B2's granularity answer, and verify the risk and mitigation are both
      present
- [x] 1.9 Add a status line stating the target state is recorded but not implemented and naming B2 as
      the implementing change, and verify the line names the change id

## 2. Cross-reference the existing records

- [x] 2.1 Add one line to `docs/decisions/0003-offline-specialist-charters.md` reading that it is
      amended in part by 0035 on stage ownership and gate placement, and verify 0003's `Status`
      still reads `accepted` and no other line of it changed (`git diff` shows a single added line)
- [x] 2.2 Verify by reading 0035 that it names the surviving 0003 claims explicitly — the six-charter
      ordering, the manifest freeze, and the forbidden-capability list
- [x] 2.3 Verify 0035 cites FR-084's style-charter bootstrap and FR-108's optional soundtrack as the
      shipped patterns the re-scope copies

## 3. Ledger and verification

- [x] 3.1 Add a `docs/implementation-ledger.md` entry for this change citing 0035, stating that it is
      documentation only and that its verification evidence is the record's existence and
      cross-references; verify the entry follows the surrounding entries' column or heading shape
- [x] 3.2 Confirm no source file changed: verify `git status --porcelain` lists only files under
      `docs/` and `openspec/`, plus the status line of the root `OPENSPEC_MANIMGX.md` working plan
- [x] 3.3 Run `openspec validate amend-planning-scope-decision --strict` and verify it passes
