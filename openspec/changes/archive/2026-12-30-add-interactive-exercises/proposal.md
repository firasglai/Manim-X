# Proposal

## Why

The owner wants interactive exercises in the same project as the videos, like Papermorph's graded quick checks. An MP4 cannot be interactive, and lesson videos must stay watch-only, so exercises are a second kind of output: interactive HTML, never video.

Programme step **H5** of `OPENSPEC_HTML.md`, implementing [Decision 0062](../../../docs/decisions/0062-interactive-html-exercises.md). Blocked by H2 (vendored runtime, JavaScript static gate) and H1 (style binding). Does not need H3. Unblocks H6, which places exercises in chapters. Depends on H0 gate 6 (a graded exercise runs offline with no network).

## What Changes

- An **exercise** is a project item holding questions, accepted answers and a grading rule per question. Numeric and algebraic answers are checked by value, not by string.
- Until chapters exist (H6), exercises belong to one implicit chapter of the project.
- Exercise content comes from exercise blocks in the project's approved `.tex` when present; otherwise the AI writes it from the project's scenes and plan. The teacher approves the questions and answer key before the HTML is generated.
- The exercise HTML is generated on the vendored runtime with the project style binding, passes the JavaScript static gate, and is never executed in the persistent agent.
- **Sandboxed preview.** The app shows an exercise in an iframe with `sandbox="allow-scripts"`, a strict content security policy, no network and no Tauri IPC.
- **Export.** Rust writes a static folder (exercise plus runtime) into the project's export directory. It opens from disk with no network, no accounts and no saved progress.
- Exercises are never rendered to MP4 and never appear inside a lesson video.
- Approvals follow existing rules: immutable revisions, frozen approvals, staleness when linked source or style changes.
- Beta acceptance is teacher-facing offline interaction and feedback. Disable upstream progress persistence explicitly: answers/scores stay in memory and reload starts fresh. Standard packaged HTML is intended for later mobile-WebView embedding; the mobile client and its integration tests remain outside this iteration (owner, 2026-12-22).

## Capabilities

### New Capabilities

- `interactive-exercises`: the exercise item, its contract and grading, generation and approval, sandboxed preview, and static export.

### Modified Capabilities

None. No existing OpenSpec capability covers exercises; scene rendering and export are unchanged.

## Impact

- PRD: sections 1.1, 6, 7, 16, 18, 22.6; NFR-07, NFR-08; Decision 0062. New FR and EX identifiers assigned at archive.
- Schemas: `exercise.schema.json`, `exercise-content-proposal.schema.json`, `exercise-approval.schema.json`; `project.schema.json` gains the exercise list.
- Python: exercise composer and charter (`charters/09-exercise-composer.md`), `.tex` exercise-block extraction in the existing LaTeX source pipeline, static gate reuse.
- Rust: exercise CRUD and export commands (IDs only), project manager storage under `exercises/<exerciseId>/`.
- Frontend: exercise list, exercise review card, sandboxed preview component.
- Security review required before archive: iframe sandbox, CSP and IPC isolation.
