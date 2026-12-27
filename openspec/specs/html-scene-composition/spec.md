# html-scene-composition Specification

## Purpose

Generate HTML scene revisions through the existing approved planning and proposal workflow, grounded in the actual bundled runtime.

## Requirements

### Requirement: Composition preserves the scene's initial engine and approved teaching plan

The initial draft task SHALL freeze the teacher's explicit or visibly inherited engine before planning; materialization SHALL preserve it in the scene. Existing tasks SHALL inherit the saved scene's immutable engine. The planner SHALL suggest an engine only for a not-yet-created scene, and the teacher SHALL confirm that initial choice before its scene task starts. HTML specifications and proposals SHALL identify HTML source and its verified runtime, not require a Python scene class. Model output SHALL NOT switch an existing scene's engine.

#### Scenario: An HTML scene is planned and generated
- **WHEN** the teacher starts an HTML scene task and approves its educational and production artifacts
- **THEN** composition produces a reviewable HTML proposal grounded in those exact revisions, the project style and the fixed HTML engine

#### Scenario: A proposal contradicts its task engine
- **WHEN** proposed source, runtime identity or scene specification names an engine different from the task
- **THEN** the proposal is rejected with a specific mismatch and the accepted source, approvals and preview remain unchanged

### Requirement: HTML composition uses verified local API evidence

The composer SHALL receive bounded excerpts and signatures from the pinned runtime's local API references, with immutable evidence identity and resolvable citations. Required APIs for the approved visual plan SHALL be reserved before the model call; missing evidence SHALL stop preparation rather than invite invented functions. Model execution SHALL use the existing isolated, tool-denied adapter, with one model child at a time and unchanged educational and production gates.

#### Scenario: Required API references are present
- **WHEN** a scene needs math, graph and text APIs provided by the selected runtime
- **THEN** the composer receives their verified bounded references and the proposal's technical citations resolve to the frozen evidence

#### Scenario: Evidence is missing or stale
- **WHEN** required references are missing, exceed the bounded context or belong to a different runtime hash
- **THEN** preparation fails before generation, reports the missing coverage and preserves the teacher's current scene

### Requirement: HTML proposals remain reviewed recoverable revisions

HTML code-only follow-ups, retries and timestamp-focused requests SHALL use the accepted source and frozen artifact/style/engine lineage. Proposals SHALL retain source hash concurrency checks, diff acceptance and retained-preview protection. Each run SHALL retain the existing maximum of two automatic repair attempts; a later teacher prompt SHALL start a new bounded run rather than be forbidden by a lifetime limit. Safety and malformed-output checks SHALL remain mandatory. This change SHALL NOT add element selection, which belongs to H4.

#### Scenario: The teacher requests another correction
- **WHEN** a previous run exhausted automatic repairs and the teacher submits a new follow-up
- **THEN** another bounded correction run is allowed with the current accepted source and history, without resetting or bypassing approval gates

#### Scenario: The accepted scene changes before proposal acceptance
- **WHEN** a proposal's base source hash no longer matches the accepted scene
- **THEN** acceptance is refused as stale and the newer accepted source and preview are preserved

### Requirement: Authored elements and timing are identifiable for later tooling

Generated HTML SHALL declare stable semantic object identifiers matching the approved scene specification and an explicit finite beat/action timeline bound to its source revision. Intentional visual groups and relationships SHALL be distinguishable from anonymous runtime DOM internals. The declaration SHALL support later layout measurements and retiming without unrestricted DOM or source-path authority.

#### Scenario: A generated scene exposes its semantic objects
- **WHEN** HTML source passes the authored scene contract
- **THEN** each declared object and timed action resolves to the approved specification, and duplicate or unresolved identifiers are rejected before proposal acceptance

#### Scenario: A code follow-up removes an object
- **WHEN** an accepted follow-up changes the object set
- **THEN** the new manifest is bound to the new source and old object selections or measurements cannot silently target a replacement object
