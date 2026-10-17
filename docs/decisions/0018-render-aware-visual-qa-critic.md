# Decision 0018: Experimental render-aware visual QA critic

Date: 2026-08-14

> **Superseded by [Decision 0032](0032-retire-the-visual-qa-critic.md) on 2026-10-14.** The critic was removed; nothing below is in force. The record is kept because it explains why the critic existed and what its acceptance bar was. `pin-current-frame` survives as the timestamp-only control of [Decision 0019](0019-sol-terra-pinned-follow-up-frames.md).

Affected requirements: FR-030-039, FR-070-081, FR-093, FR-100-106, RE-06, RE-09-10, NFR-01-11; Phase 7.10 and 7.10.1.

## Context

The bounded Phase 7 repair path diagnoses render, validation and runtime failures, but a technically successful Preview may still contain visible overlap, clipping, occlusion, poor alignment or lifecycle inconsistencies. The proposed plan called this Increment 7.9, but the current canonical PRD already assigns 7.9 to conversational code-only follow-ups. Reusing that number would erase an active increment and its evidence.

The studio is local-first and provider-neutral. Remote transmission must be explicit, accepted code cannot be silently replaced, task evidence must remain application-owned and credentials must not reach the isolated Manim process.

## Decision

- Implement the feature as Phase 7.10 while preserving the requested FR-100-104 behavior.
- Add an explicit per-Preview Visual QA action. It sends eight rendered midpoint frames and only bounded approved scene/style expectations.
- Own the critique and persisted run schemas. `google/gemma-4-26b-a4b-it:free` through OpenRouter is the first experimental adapter, not a project-file or artifact dependency.
- Read `OPENROUTER_API_KEY` only from the persistent agent environment. The agent may load a gitignored repository-root `.env` at startup so later provider keys can live in the same local file. Never expose or persist the file through the frontend, and continue filtering credentials from Codex, FFmpeg and Manim subprocesses.
- Treat critic failure as inconclusive or failed QA without changing accepted code, task completion or the retained Preview.
- Route actionable findings into GPT-5.6 as structured repair evidence. The existing diff review, accepted-source hash checks, duplicate rejection, isolated rendering and shared two-proposal limit remain mandatory.
- Require another explicit action after every rerender; no autonomous remote inspection loop is introduced.
- Expose Gemma in the chat model control as a Visual QA role, never as a planning or source-generation model. A focused modification may pin the current scene-local Preview time and replace the nearest midpoint with that exact frame while retaining an eight-frame request.

## Consequences

The application can evaluate visible output that text-only generation cannot observe while keeping model responsibilities separate. Frame/run evidence is portable and auditable, and a provider outage cannot block manual rendering or export. Static frames support spatial and coarse lifecycle findings only; fine-grained timing and full-video analysis remain out of scope. Live model quality, privacy-compatible routing, rate limits, the 12-render evaluation and rebuilt-native acceptance remain required before the feature can be treated as core production behavior.
