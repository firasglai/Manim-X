# interactive-exercises Specification

## Purpose
Let a teacher review, try and export offline interactive HTML exercises without storing learner progress or building the future mobile client.

## Requirements

### Requirement: An exercise has approved educational content and deterministic grading

An exercise SHALL own questions, answer keys and a declared grading rule with accepted input/domain constraints. The teacher SHALL approve that content before HTML generation. Content SHALL come from explicitly approved exercise blocks when available, otherwise from the approved plan/scenes. Numeric answers SHALL be checked by declared value/tolerance and algebraic answers by supported mathematical equivalence within declared domains, not raw string equality. Unsupported or ambiguous grading rules SHALL be rejected before approval rather than marked correct by a model guess. Learner input SHALL never be evaluated as program code.

#### Scenario: Equivalent supported answers are entered
- **WHEN** a learner submits supported numeric or algebraic forms with the same value under the approved rule
- **THEN** they receive consistent immediate grading and explanatory feedback during the current session

#### Scenario: The answer rule cannot be evaluated reliably
- **WHEN** a question needs unsupported equivalence, lacks domain/tolerance or has contradictory keys
- **THEN** approval/generation is blocked with the question's reason and the teacher can correct its content without losing the prior accepted revision

### Requirement: Exercises use isolated HTML and remain separate from lesson videos

Generated exercise HTML SHALL use the pinned local runtime, frozen project style and mandatory static policy. Preview SHALL run in a sandboxed frame with no native IPC, unapproved resources or network. Exercises SHALL NOT be inserted into lesson videos or exported as MP4. Each exercise SHALL belong to the implicit chapter before H6 and exactly one explicit chapter afterward.

#### Scenario: The teacher tries an approved exercise
- **WHEN** the teacher opens its preview and answers questions
- **THEN** the preview accepts interaction and displays grading without executing generated code in the persistent agent or main desktop origin

#### Scenario: Exercise code attempts a forbidden capability
- **WHEN** code requests network, storage, native IPC or an unapproved resource
- **THEN** policy or isolation prevents it and rejected code cannot replace the accepted exercise

### Requirement: Learner answers and progress exist only in the current session

Exercise answers, scores and feedback SHALL be ephemeral in-memory state. The application and exported runtime SHALL NOT persist them in local/session storage, IndexedDB, cookies, files or a server, and SHALL NOT send analytics or results. Reloading/reopening SHALL start fresh. Authoring artifacts, teacher approvals and accepted exercise source SHALL still be persisted normally; they are not learner progress.

#### Scenario: An exercise is reopened
- **WHEN** a teacher or learner answers questions and reloads or reopens the exercise
- **THEN** previous answers and scores are absent and the exercise starts with its initial state

#### Scenario: The vendored runtime contains progress persistence
- **WHEN** an upstream progress hook would store an answer, score or position
- **THEN** the application adaptation disables that hook in preview and export rather than relying on a browser storage exception

### Requirement: Static exercise export is portable and preserves accepted work

Export SHALL atomically create a self-contained static folder containing the accepted exercise and its approved runtime/resources. It SHALL work from disk without an online service or package download, and use standard HTML suitable for later embedding in a mobile WebView without requiring a native bridge. Building/integrating that mobile client, SCORM and learner tracking SHALL remain deferred. Source/style changes SHALL create revisions and mark affected exercise lineage stale without erasing accepted exports.

#### Scenario: A folder is opened without internet
- **WHEN** the exported exercise is opened from disk in a supported desktop browser
- **THEN** all questions, fonts, math and grading operate using packaged resources with no persisted progress

#### Scenario: Export or an upstream update fails
- **WHEN** output staging fails or a source/style revision supersedes the exercise's frozen lineage
- **THEN** the previous export remains accessible, stale status is explicit and an unapproved replacement is not silently exported
