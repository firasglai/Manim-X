# Spec Delta

## Purpose

Keeps an exact, immutable record of the prompt every planning, interview and composition model call received, for every agent engine, and lets the user read it from the chat that owns the run without exposing paths or arbitrary file access to the frontend.

## ADDED Requirements

### Requirement: Every model call records its prompt
For every model call made by any agent engine (Codex CLI, Claude Code CLI or Cursor CLI), including plan-mode interview, educational and production checkpoints, targeted regeneration, project planning, Phase 7 composition, pre-proposal correction, render repair and Cursor format retries, the system SHALL record the exact text delivered to the engine. The record SHALL also name its engine, model, delivery method (stdin for every engine today), call kind, sequence within the job, and the SHA-256 of the recorded text. Recording SHALL happen before the child starts, so that failed, cancelled and timed-out calls are also recorded.

#### Scenario: Codex checkpoint recorded
- **WHEN** an educational checkpoint runs on Codex CLI
- **THEN** a prompt record exists whose text equals the stdin payload sent to Codex and whose engine is `codex-cli`

#### Scenario: Cursor call with format retry
- **WHEN** a Cursor call needs its single format retry
- **THEN** two prompt records exist for that job, the initial prompt and the retry prompt, in call order

#### Scenario: Cancelled call still recorded
- **WHEN** the user cancels a composition while the child is running
- **THEN** the prompt record for that call exists and the execution is marked cancelled

### Requirement: Prompt records are immutable project artifacts
Prompt records SHALL be stored inside the project under an application-owned planning folder outside the disposable run cache, written once and never modified. The execution record SHALL list the IDs of the prompt records it produced. Each record SHALL be validated against its JSON Schema, and its stored hash SHALL match its text when it is read. Prompt records SHALL NOT contain credentials or environment variables.

#### Scenario: Cache cleanup keeps the record
- **WHEN** the project's run cache is deleted after a run completed
- **THEN** the prompt records of that run remain readable

#### Scenario: Tampered record is refused
- **WHEN** a prompt record's text no longer matches its stored hash
- **THEN** reading it fails with an integrity error and no text is shown

### Requirement: Prompt sent is viewable from the owning chat
The chat that owns a run SHALL offer a read-only **Prompt sent** view for each model call in that run, with copy-to-clipboard. This covers the project plan chat in the sidebar and scene chats. The frontend SHALL request a record only by execution and prompt-record IDs through a bounded command. It SHALL NOT receive file paths, and SHALL NOT be able to read any file other than a prompt record of the active project. The view SHALL be labeled as the application-authored input, not model reasoning.

#### Scenario: Open prompt from the project plan chat
- **WHEN** the user opens the project plan chat and selects Prompt sent on the educational planning run
- **THEN** the exact recorded prompt text is shown read-only with its engine, model, call kind and time

#### Scenario: Foreign ID rejected
- **WHEN** the frontend requests a prompt record ID that does not belong to the active project or has an invalid shape
- **THEN** the command fails without reading any file

### Requirement: Prompt recording does not change model behavior
Recording and viewing prompts SHALL NOT change the payload sent to any engine, prompt template versions, gates, artifacts or proposal acceptance.

#### Scenario: Payload unchanged
- **WHEN** the same checkpoint input runs with prompt recording enabled
- **THEN** the bytes delivered to the engine are identical to those delivered without it
