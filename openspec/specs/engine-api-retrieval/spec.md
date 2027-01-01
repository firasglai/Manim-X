# engine-api-retrieval Specification

## Purpose
Provide bounded local engine API evidence whose exact source, target version and
retrieval identity can be reconstructed for every scene composition attempt.

## Requirements

### Requirement: Verified engine documentation identity

The system SHALL use an application-owned immutable API snapshot associated with the
verified ManimGX engine version. Its identity MUST include engine ID/version, upstream
source, exact source checksum and evidence of that version association. The source SHALL
be available locally before composition and SHALL NOT be downloaded during a scene job.

#### Scenario: Matching local snapshot
- **WHEN** the selected verified engine is ManimGX 0.1.1 and its verified snapshot is present
- **THEN** API retrieval uses those exact local bytes and records their identity without a network request

#### Scenario: Snapshot unavailable or incompatible
- **WHEN** the snapshot is missing, has a wrong checksum, lacks verified version association or targets another engine/version
- **THEN** GX composition stops with a structured preparation diagnostic before any model child starts, preserving accepted source and media

### Requirement: Deterministic scene-specific bounded evidence

The system SHALL retrieve API slices from the frozen approved scene specification and,
for modify or repair operations, the frozen change request or failure evidence. It MUST
record the normalized query, its hash and exact input hashes. Identical inputs and tool
identities SHALL produce identical ordered evidence, including deterministic score ties.
Evidence SHALL include only positive-relevance chunks, at most 12, and the complete
formatted API context including citation headers MUST fit within 24,000 Unicode characters.

#### Scenario: Relevant API hits
- **WHEN** a frozen scene query has relevant API documentation
- **THEN** at most 12 positive-score slices are supplied in deterministic order with stable citation IDs, exact line/section locators, excerpts and hashes

#### Scenario: No useful context
- **WHEN** normalization produces an empty query, retrieval has no positive hits or no complete excerpt fits the context budget
- **THEN** the system reports API context unavailable and starts no GX model child rather than presenting an empty or arbitrary result as grounded

### Requirement: Disposable index and preserved source

The system SHALL treat index data as disposable and distinguish its engine/version,
source checksum and extraction, chunking, indexing and library identities. It MUST rebuild
invalid derived data from a verified source and MUST retain old immutable evidence.

#### Scenario: Corrupt cache with valid source
- **WHEN** cached chunks or index data fail integrity or identity verification
- **THEN** the system rebuilds from the verified local snapshot and returns the same deterministic result as a clean build

#### Scenario: Upgrade or unrecoverable source failure
- **WHEN** engine, snapshot or retrieval-tool identity changes, or verified source bytes cannot be read
- **THEN** old indexes are not reused under the new identity, old evidence remains readable, and unsuccessful preparation returns a diagnostic without mutating approved artifacts

### Requirement: API provenance is distinct from educational sources

Every API bundle SHALL be immutable and content-addressed, recording source identity,
query/input hashes, tool versions, retrieval settings and the exact ordered slices actually
supplied. API citations MUST occupy a technical namespace separate from educational
citations. Historical LaTeX bundles and tasks without API evidence SHALL remain readable.

#### Scenario: Coexisting evidence
- **WHEN** a task has both educational LaTeX evidence and API evidence
- **THEN** each resolves through its own provenance kind and API material cannot authorize an educational claim or change source-pack approvals

#### Scenario: Forged or changed evidence
- **WHEN** an evidence reference, body hash, excerpt, locator or source identity cannot be verified
- **THEN** the system rejects it before model launch or proposal commit and does not rewrite an existing immutable bundle

### Requirement: Native ownership and local preparation

The system SHALL resolve sources, storage and engine identity within the native host and
local agent boundary. Frontend callers SHALL supply task/proposal identifiers only. API
preparation MUST NOT evaluate scene code, follow document instructions or links, invoke
another model, or expand frontend filesystem/network authority.

#### Scenario: Normal scene preparation
- **WHEN** an approved task requests GX composition through the existing bounded action
- **THEN** native preparation freezes local API evidence before the single isolated composer invocation, and scene execution remains in an isolated renderer

#### Scenario: Caller attempts to override provenance
- **WHEN** a caller supplies an arbitrary path, URL, engine identity or forged evidence reference
- **THEN** the request is rejected without reading that source or issuing a network request
