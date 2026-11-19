# 0050: Pre-proposal automatic correction of a rejected scene-code source

Date: 2026-11-19

Status: Backend, desktop display of the rejected evidence and the manual "Fix with AI" action are implemented and tested offline (a stand-in model child, cargo tests, jsdom). A live model run and native acceptance in the Tauri window are pending.

Affected requirements: FR-074, FR-127, RE-12, FR-086, PRD section 22.4. Extends FR-074; it does not change it.

## Context

The code checkpoint validates every model-produced proposal offline before a proposal exists: syntax, exactly one scene class, the safety/import check (FR-086) and RE-12's static gate. A failure of any of these ended the task. The model never saw why its source was refused, the rejected source was discarded, and the user could only start the task again from scratch. A typical case is `import numpy as np`, which the flat import allowlist rejects. These checks are deterministic and cost no render, so a second look by the model is cheap and cannot waste a render slot.

FR-074 and section 22.4 bound the post-render repair: two reviewed repair proposals per root proposal, driven by a stored failed-render record. That mechanism applies to an accepted proposal that then failed to render. It does not apply here, because no proposal exists yet.

## Decision

A separate, earlier loop. When `materialize_scene_code` raises `CODE_SYNTAX_INVALID`, `SCENE_CLASS_INVALID`, `CODE_SAFETY_INVALID` or `CODE_STATIC_VALIDATION_BLOCKED`, the persistent agent re-invokes the same isolated model child, by the same launch function and with the same filtered environment, with the rejected source and the structured findings, at most **two** times per code job.

- **Bounded and fixed.** The limit is the constant `MAX_AUTO_REPAIRS = 2` in `planning/pre_proposal_repair.py`. It is not a setting and not an input.
- **Offline only.** No render is queued, no scene code is executed or imported, and the rejected source is only hashed, parsed with `ast` and quoted back to the model. The model never gains a tool.
- **Full validation every time.** Each reply, original or corrected, goes through the whole of `materialize_scene_code` against the job's original parameters. The safety gate is not bypassed, ordered differently or loosened.
- **Distinct from the post-render repair.** The correction travels in a new prompt field, `preProposalCorrection`, and a prompt rule. The existing `repairAttempt`, `renderError`, `repairHistory` and `previousProposalHashes` are neither read nor advanced by it, so the two-proposal quota of FR-074 is unchanged. A repair proposal that is itself corrected keeps `repairAttempt = 1`; the corrections do not consume that quota. `staticFindings`, which the composer prompt already defines for this evidence, carries the findings: the gate document itself for a gate rejection, and the same finding shape (`ruleId`, `severity`, `line`, `message`) for the other three codes.
- **Not a retry of everything.** Output-contract (`CODE_OUTPUT_INVALID`), API grounding and citation, repair-evidence, duplicate-repair, cancellation and infrastructure failures are not defects of the source and are never retried.
- **A repeated source fails.** A reply whose SHA-256 equals an already rejected source ends the job as `DUPLICATE_CORRECTION_PROPOSAL`; it does not consume another call. The hashes of earlier rejections are named in the prompt.
- **Cancellation** is honoured before each correction and during it; a cancelled job keeps the evidence gathered so far.
- **The user still reviews.** The result of a successful correction is the ordinary `needs_review` proposal: the same diff review, explicit acceptance, backup and isolated 480p preview render as any proposal. Nothing is installed automatically, and no extra approval is bypassed.
- **Exhaustion keeps the old behavior.** After two corrections the last failure is surfaced exactly as before, with its code and `scene-code-findings.json`.

## Manual Fix with AI

The automatic loop gives up after two corrections. The user can then ask AI to fix the rejected code from the same scene chat; this is a retry of the failed task's own code checkpoint with the stored evidence, not a new task and not the post-render repair.

- **IDs only.** `fix_rejected_scene_code(taskId, jobId, attempt, note?)`. The frontend names the task, the failed job and the rejected attempt, plus optional free text. Rust re-reads its own `rejected-proposal.json` (same project, run, job and size checks as `read_rejected_scene_code`), requires `jobId` to equal the `lastFailedJobId` it recorded, and builds `preProposalCorrection` itself (`origin: "manual"`, source, issues, host-computed hashes of every refused source, a source-free history, the note). The source is never carried by React.
- **Same gates.** The ordinary code-checkpoint request is rebuilt (the plan must still be approved), API grounding runs as for any code job, the agent validates the supplied object (shape, sizes, recomputed hash; unknown keys dropped; malformed fails before any model call), shows the first model call the source, the findings and the note, and runs the full `materialize_scene_code` on every reply. A reply whose hash is already in `rejectedSourceHashes` fails as `DUPLICATE_CORRECTION_PROPOSAL` without another call. The prompt version is not bumped: the extra field and rule exist only when the field is present.
- **Bounded.** `MAX_MANUAL_FIX_ATTEMPTS = 3` per task, enforced in Rust and recorded as `manualFixAttempts` / `manualFixes` in the task manifest (additive, source-free). Each manual request is a fresh job with its own two automatic corrections, so at most three model replies per request and nine per task; the post-render repair quota (FR-074) is separate and untouched. A request refused before it starts does not consume an attempt; an infrastructure failure after it started does. This keeps PRD section 22.4's "no unlimited loops" intact.
- **Still reviewed.** A successful fix is an ordinary `needs_review` proposal behind the same diff review, acceptance, backup and preview render. Nothing is installed or accepted automatically.
- **In the chat.** The Rejected code view's button and a chat action both start it. While rejected evidence exists on the open failed task, a message sent in the composer is the fix instruction (a chip shows this and can be removed to start an ordinary new request). Each fix appears in the conversation from the persisted record, and the existing `auto-repair` stage label shows progress.

## Evidence

On any failure that rejected at least one source, the job directory gains `rejected-proposal.json`, validated by `schemas/rejected-scene-code.schema.json`: every rejected source in order with its SHA-256, detected class, failure code and issues normalized from all four producers into one shape (category, message, severity, line, column, rule), plus `finalAttempt`, `autoRepairAttempts` and the terminal code. `planning-execution.schema.json` gains an optional `preProposalRepair` summary. The progress stage `auto-repair` (attempt, maxAttempts, failureCode, categories, lines) lets the UI say that validation is being fixed. A job that succeeds after corrections records only the count in its execution record, so a clean proposal is not decorated with discarded sources.

The sources in this file are untrusted model output. They are displayed and diffed, never executed or imported.

## Consequences

- At most three model replies per code task instead of one, all before any render, and token usage across them is summed in the execution record. Latency of a failing task grows by up to two model calls.
- A task that would previously have failed on its first import mistake can now complete, with the same human review.
- The prompt template version is not bumped: the new field and rule exist only on a correction call; the first-attempt payload is unchanged.
- Rust and the frontend gain a read-by-ID path for `rejected-proposal.json` (`read_rejected_scene_code(task_id)`, using a `lastFailedJobId` the host records on the task) and a label for the `auto-repair` stage. The persisted file and stage are additive and ignored by an older host.
- PRD section 22.4 is not rewritten; this record is the specification of the earlier correction step until the next PRD revision.
