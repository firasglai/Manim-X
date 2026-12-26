# Spec Delta

## MODIFIED Requirements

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
