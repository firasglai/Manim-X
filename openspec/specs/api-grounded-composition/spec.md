# api-grounded-composition Specification

## Purpose
Make each ManimGX code proposal auditable against the exact local API excerpts supplied
to its isolated composer, while preserving approval, review and repair boundaries.

## Requirements

### Requirement: Engine-bound grounded composer input

For every GX generate, code-only modify and repair attempt, the system SHALL require
valid current API evidence matching the verified selected engine before launching the
composer. The composer SHALL receive the frozen bounded excerpts and matching engine
facts with the approved scene chain. It SHALL NOT search source documents or the network.

#### Scenario: Approved scene with valid context
- **WHEN** both planning gates are current and local API preparation succeeds
- **THEN** the existing single composer receives the exact evidence and target engine identity and produces one reviewable code proposal

#### Scenario: Missing gates or incompatible API context
- **WHEN** a required approval is stale or evidence targets a different engine/version
- **THEN** no composer is launched, the failed preparation is recorded, and accepted code and retained media are preserved

### Requirement: Verifiable citations on every GX proposal

A new GX proposal SHALL record at least one API citation from the exact supplied context
and its immutable bundle reference. Every citation MUST resolve to a supplied chunk in
that bundle; references to retrieved-but-omitted chunks SHALL NOT count. Validation MUST
reject invented citations before materializing a proposal. This proves provenance, not
that every API call is correct; the static gate and isolated render remain mandatory.

#### Scenario: Valid returned citation
- **WHEN** the composer returns a schema-valid proposal with citations resolving to supplied API chunks
- **THEN** the application persists their exact bundle/chunk identities alongside the proposal for diff review and audit

#### Scenario: Missing or invented citation
- **WHEN** GX output omits citations, cites an unknown bundle/chunk or cites an excerpt excluded by the budget
- **THEN** proposal materialization fails with a structured diagnostic and cannot replace accepted source or bypass validation

### Requirement: Reconstructable attempt provenance

Every GX composition execution SHALL freeze its API evidence before model launch and
include its identity in the input hash. Retry/resume SHALL use that attempt's frozen context;
a changed query, source or engine requires a new attempt and bundle identity. Reopen MUST
resolve stored evidence without fetching the upstream site. Follow-ups and repairs MUST
retain their own provenance and preserve the existing two-repair bound.

#### Scenario: Reopen and repair
- **WHEN** a proposal is reopened or an eligible repair is prepared from its stored failure
- **THEN** the original proposal still resolves to its exact original evidence and a new repair records its own evidence without replacing history

#### Scenario: Frozen evidence lost or engine changed
- **WHEN** retry/resume cannot resolve its frozen bundle or the verified engine no longer matches
- **THEN** the old attempt is not silently resumed with new context and the system reports the incompatibility without changing approvals

### Requirement: Preserve manual and fallback behavior

API evidence SHALL be mandatory only for newly generated GX proposals. Manual rendering,
historical proposal inspection, educational planning and CE fallback SHALL NOT require
a GX documentation bundle. GX evidence SHALL NOT be supplied to a CE composer; A3 SHALL
not claim CE AI composition compatibility beyond the established downstream release gates.

#### Scenario: Manual or legacy operation
- **WHEN** a manual render or historical task without API fields is opened
- **THEN** it remains usable under its existing engine and validation rules without fabricating API provenance

#### Scenario: CE fallback selected
- **WHEN** runtime selection chooses CE instead of GX
- **THEN** the GX composition preparation path is not entered, no GX evidence is substituted, and existing CE composition policy applies with any unmet release gate reported explicitly

### Requirement: Grounding acceptance measures the renamed API risk

A3 acceptance SHALL retain a real composition run with resolvable API citations and a
successful static check and isolated render. The acceptance corpus MUST exercise the
renamed or removed CE identifiers identified by the migration spike, using verified GX
documentation for replacements. No retired CE identifier SHALL be used as an engine API
in accepted corpus output. Literal labels/comments containing the same words MUST NOT
be mistaken for API use; success SHALL NOT claim whole-library compatibility.

#### Scenario: Grounded corpus succeeds
- **WHEN** the recorded acceptance scenes compose against the verified snapshot
- **THEN** each resulting proposal resolves its citations, uses documented GX API instead of retired CE identifiers, and passes the existing static/render path with retained evidence

#### Scenario: Retired identifier or keyword warning appears
- **WHEN** an acceptance proposal uses a retired CE API identifier or returns a measured keyword warning
- **THEN** the retired identifier fails A3 corpus acceptance, while the keyword finding retains A2's warning severity and does not become a new universal runtime blocker

### Requirement: Engine migration guide in every GX prompt

Every GX composer prompt SHALL include the verified snapshot's own scene-authoring differences from Manim CE, verbatim
with line locators and bounded to 6,000 characters, independently of the scene query. The guide SHALL NOT count as ranked
evidence, alter a bundle identity or be citable. Where a measured fact of the pinned engine contradicts the unversioned
documentation, the application rule SHALL state the measured fact and take precedence. CE prompts SHALL NOT carry the guide.

#### Scenario: Scene wording never mentions migration
- **WHEN** a GX scene query shares no terms with the migration page
- **THEN** the prompt still contains the guide, and the citable context is exactly the frozen evidence

#### Scenario: Documentation imports a rejected library
- **WHEN** a supplied excerpt writes `import numpy`
- **THEN** the prompt states that the pinned star import provides `np` and that `import numpy` is rejected
