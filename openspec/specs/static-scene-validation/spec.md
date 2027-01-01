# static-scene-validation Specification

## Purpose
Report scene API defects before expensive rendering using the selected engine's static
surface, with auditable severity, source locations and honest validation coverage.

## Requirements

### Requirement: Static validation never evaluates scene code

The application SHALL statically validate scene source before render-cache reuse or scene
subprocess execution and before returning a composed proposal for enqueue. It SHALL retain
the RE-07 AST checks and caller-scoped FR-086 import policy for Manim. For HTML it SHALL parse the document, styles and JavaScript without executing them, reject network/dynamic-code/storage APIs and unapproved resource references, and report unsupported syntax or incomplete analysis without a clean-pass claim. Required HTML policy-parser failure SHALL block HTML execution. Nothing in the scene under test
SHALL be imported, evaluated or constructed inside the persistent agent to produce findings.

#### Scenario: Validation checks a source with a module-body side effect

- **WHEN** the application validates source whose module body would write a file or raise
  if executed
- **THEN** validation analyzes source without performing the side effect or importing it,
  and any static failure is reported without executing the scene in the persistent agent

#### Scenario: A forbidden import is used in composed source

- **WHEN** composed GX code imports a package outside FR-086's flat allowed set
- **THEN** the existing import-policy check rejects the proposal with source evidence,
  while a permitted `manimgx` import is not rejected for using the selected engine

#### Scenario: A manual scene uses an installed permitted-by-render extra import

- **WHEN** hand-edited source uses an installed import outside the composition-only
  allowlist and violates none of RE-07's banned constructs
- **THEN** the composition allowlist is not newly imposed on that render, and a genuinely
  missing import or an existing safety violation still receives its applicable failure

#### Scenario: HTML source contains a forbidden operation
- **WHEN** generated or manual HTML references a forbidden network, dynamic execution, storage or resource primitive
- **THEN** the policy returns source-located findings before cache reuse or browser execution and preserves earlier media

#### Scenario: The required HTML parser is unavailable
- **WHEN** the HTML policy stage cannot safely parse or analyze the submitted source
- **THEN** HTML execution is refused with incomplete-check evidence rather than using Manim's degraded optional-type-check policy as permission to execute

### Requirement: Pinned GX types expose unknown API usage

For ManimGX, static findings SHALL identify an unsupported constructor keyword, an unknown
mobject attribute/method and a misspelled class name against the verified pinned static
types. Findings SHALL identify the offending source location and symbol where statically
recoverable, and retain the supported signature or accepted spelling when available.
An exit-0 renderer SHALL NOT erase a static diagnostic about silently ignored API usage.

#### Scenario: An unsupported keyword would render with the wrong appearance

- **WHEN** source contains `m.Circle(colour=m.BLUE)` against ManimGX 0.1.1
- **THEN** static evidence identifies `colour` as an unknown keyword and retains the real
  signature or evidenced accepted spelling, reports `CODE_UNKNOWN_KEYWORD` as a warning,
  permits rendering and does not claim that its clean layout report proves the keyword
  was honored

#### Scenario: An unknown object member or class would fail rendering

- **WHEN** source uses the measured unknown member forms `circle.set_colour(...)` or
  `circle.radius_in_pixels`, or the misspelled class `m.Cirlce(...)`
- **THEN** static evidence reports the source defects before render-child execution with
  the corresponding measured blocking classification, and the composed proposal cannot
  reach enqueue while those blocking findings remain

#### Scenario: Library types cannot resolve a dynamic call

- **WHEN** a call uses unresolved dynamic bindings or keyword expansion that static
  analysis cannot prove against the selected type declarations
- **THEN** coverage records it as unchecked/partial, does not invent an accepted signature
  or spelling and does not present an empty diagnostic list as full validation

### Requirement: Severity and blocking behavior require engine-specific evidence

Except for the existing RE-07 safety policy, a GX finding SHALL receive `blocking` severity
only when the represented defect is measured to fail a real GX render, and `warning`
severity when measured to render successfully with wrong output. A warning SHALL NOT
prevent rendering; a blocking finding SHALL prevent render-child execution and proposal
enqueue. Checker exit status alone SHALL NOT be evidence of a failed render. A migrated
rule without GX outcome evidence SHALL NOT be enabled with an invented severity.

#### Scenario: A measured runtime defect blocks execution

- **WHEN** validation identifies a defect whose GX render measurement fails, such as the
  A0 unknown-member or misspelled-class fixtures
- **THEN** the result is blocked with its measured rule, location and compatible RE-09
  category, no render child starts and previous successful media remains available

#### Scenario: A measured nonfatal defect produces a warning

- **WHEN** an enabled rule identifies a GX defect measured to render exit 0 with wrong
  output
- **THEN** the finding travels as advisory evidence, does not by itself prevent rendering
  and does not acquire blocking severity merely because the checker returned exit 1

#### Scenario: An unknown keyword is the only finding

- **WHEN** the verified GX type check detects the measured unknown keyword and no other
  applicable check produces a blocking finding
- **THEN** the result is `passed_with_warnings`, the composer receives the keyword finding
  as advisory evidence, the proposal is not rejected for that warning and a requested
  render is permitted to proceed despite the checker's diagnostic exit 1

#### Scenario: A CE rule has no measured GX outcome

- **WHEN** a migrated heuristic has only CE evidence or its GX outcome is unknown
- **THEN** implementation acceptance remains incomplete for that rule until its GX fixture
  and known-good controls are measured, and no unmeasured blocking claim is emitted

### Requirement: Findings preserve provenance and honest coverage across engine changes

Every result SHALL identify its source hash, selected class for Manim or entry point for HTML, engine ID/version, actual
checker/version when available and checked static-surface identity. It SHALL report total
versus provably checked calls/keywords and explicit incomplete-stage status/reason.
Repeated equivalent defects SHALL fold into one finding with remaining source sites.
Historical CE documents SHALL retain their original identities and meanings; a GX result
SHALL NOT pretend to use the retired runtime-generated surface. Different engine, type
surface or checker identities SHALL NOT be treated as comparable checks.

#### Scenario: GX findings cross the existing agent evidence path

- **WHEN** a GX validation result is returned with a proposal or failed render request
- **THEN** its versioned findings validate against the shared contract, preserve source
  locations, engine/type provenance and folded sites, and use an existing lifecycle event
  so a pending render call is not resolved by a spurious event name

#### Scenario: Historical CE findings are reopened

- **WHEN** retained evidence contains the earlier CE findings document and generated
  surface hash
- **THEN** that document remains readable as historical CE evidence and is not relabeled
  GX, counted as current GX coverage or rewritten to a fabricated static-type identity

#### Scenario: Type declarations or engine identity cannot be verified

- **WHEN** the engine/type-surface identity needed for a check cannot be established
- **THEN** the result explicitly records unavailable validation coverage, cannot be compared
  as a fully checked pass and cannot authorize a cache hit under an unverified engine

HTML findings SHALL carry their HTML parser/policy version, runtime identity, source hash and recoverable object IDs instead of a fabricated Python class or GX type surface. Legacy Manim findings SHALL remain readable and unchanged.

#### Scenario: An HTML finding is reopened
- **WHEN** the source, runtime or policy identity differs from retained findings
- **THEN** the old result is shown as historical evidence and cannot establish a current checked pass or authorize a cache hit

### Requirement: Checker failure is visible degraded validation

Missing, mismatched, disabled, timed-out, unstartable or internally failing type checking
SHALL leave the available AST checks active and SHALL explicitly report incomplete
coverage with a reason. An unsupported or unparsed diagnostic result SHALL NOT be reported
as a complete pass. The established degraded-render policy SHALL permit rendering unless
an available check independently blocks it; unavailable tooling alone SHALL NOT masquerade
as a scene-code defect. CE fallback SHALL NOT claim GX static-type coverage.

#### Scenario: The checker times out after runtime readiness

- **WHEN** the checker exceeds its bounded timeout during an otherwise ready render request
- **THEN** AST validation still runs, evidence records unavailable type checking and its
  reason, and rendering can proceed only without an independently supported blocker

#### Scenario: An exit-1 checker result cannot be parsed completely

- **WHEN** the checker reports diagnostics but some output cannot be interpreted safely
- **THEN** the raw bounded UTF-8 evidence is retained, coverage is incomplete rather than
  clean, and any successfully parsed supported blocking finding still prevents execution

#### Scenario: A CE fallback has no verified API checker

- **WHEN** a compatible CE scene is rendered through the verified fallback without a
  verified applicable type checker
- **THEN** the available CE AST/policy checks remain effective, API coverage is explicitly
  partial/unavailable and no GX declaration identity is used to claim CE was fully checked

### Requirement: Retired engine names are reported with their replacement

For ManimGX, the static gate SHALL report each use of a name the pinned engine marks deprecated as
`CODE_DEPRECATED_API`, with its source line and the engine's own replacement text. The finding SHALL be a warning,
because such code was measured to render. A name absent from the pinned engine SHALL keep its existing blocking rule.

#### Scenario: Retired alias still renders
- **WHEN** a scene uses `ApplyMethod` or `MovingCameraScene` on ManimGX 0.1.1
- **THEN** the result carries a `CODE_DEPRECATED_API` warning naming the current API and the render may proceed

#### Scenario: Name no longer exists
- **WHEN** a scene uses `ShowCreation`
- **THEN** the gate reports the existing blocking unknown-name finding
