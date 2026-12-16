# Implementation prompt: TeX-based scene suggestions and readable interview chat

Use this prompt to continue or review the increment in `C:\Users\Firas\orca\workspaces\educational-video-studio\Engine-Fix`.

Current handoff: both scopes are implemented locally; inspect the existing changes before continuing, rather than creating duplicate components or commands. [Decision 0059](../decisions/0059-project-scene-suggestions-and-interview-layout.md) records the final contract and evidence. Existing approved plans need revision/regeneration to acquire the new suggestions; no historical artifact is silently rewritten.

## Goal

Implement two user-authorized improvements with exactly two specialist subagents and a coordinating parent:

1. The first whole-project educational plan recommends an ordered scene breakdown, grounded in the attached TeX, with a suggested scene count and allocated runtime. Display the suggestions in project chat with an individual **Build scene** action that opens a dedicated scene chat and starts the normal production workflow.
2. Make long AI interview questions, answer choices and historical answers readable in chat. Preserve full text, paragraph breaks, accents and keyboard accessibility at narrow and desktop widths.

This is implementation work, not just a design proposal. Keep the existing architecture, styles and human approval gates. Deliver a tested result and distinguish automated verification, real visual checks and live model quality evidence.

## Read first

- `AGENTS.md`; `docs/prd.md` is canonical.
- PRD FR-060/062/064-069/075-081/084/092/129; CH-03/05/06; LTX-05/07/09; NFR-03/05/08-11.
- `docs/agent-pipeline.md`.
- Decisions 0035 and 0047: project education is implemented, but ordered scene breakdown (B3) was explicitly deferred.
- `OPENSPEC_MANIMGX.md`, B3.
- Decision 0058 and `schemas/planning-production-native-storyboard.schema.json`: preserve the newly enabled native storyboard transport for Codex Checkpoint 2.
- `schemas/curriculum.schema.json`, `schemas/scene-task.schema.json`, source/retrieval evidence contracts.
- `renderer/renderer_agent/planning/{sol,latex_retrieval,validation}.py`.
- `apps/desktop/src-tauri/src/{project_manager,lib}.rs`, project-manager submodules, frontend types/services, `App.tsx`, `EditWorkspace.tsx`, `PlanReviewCards.tsx` and shared chat components.

## Current behavior and boundaries

- A project-plan task runs educational charters 01-04 once for the whole video (30 seconds to 30 minutes). Approval activates five immutable educational artifacts as `activeEducationPackage`.
- New scene tasks reuse that package and the project style. Their educational gate is already approved; each still needs production review, code review and the existing isolated rendering path.
- Curriculum currently contains ordered acts, a through-line and estimated act durations. It does not yet emit a persistent scene list or provide a per-suggestion build action.
- Each reuse scene-spec records `curriculumActs`; retain and validate that lineage.
- TeX is safely extracted, never compiled or executed. Retrieval is currently limited to 12 chunks and 24,000 model-context characters. A few retrieved excerpts cannot honestly establish whole-document coverage.
- The eight artifact types remain fixed. Put the scene breakdown inside the existing curriculum rather than adding a ninth artifact.
- Codex Checkpoint 2 now sends a native typed storyboard beside legacy style/spec `contentJson` in one call. Educational transport and historical artifacts remain compatible. Do not introduce unsupported references, `allOf` or shape composition in Codex output schemas.
- The persistent Python agent never executes scene/Manim code. React uses approved ID-bounded Tauri commands; it never gains unrestricted shell/filesystem access.
- This checkout contains unrelated changes. Preserve them. No blanket reset, cleanup, dependency churn or automatic commit.

## Scene suggestions acceptance criteria

- Add a typed, ordered `suggestedScenes` collection to project curriculum content, preserving legacy/per-scene curricula without the new field.
- Entries have stable IDs, concise titles and objectives, estimated scene durations, curriculum-act references and source-section provenance. Derive displayed scene count from the collection rather than an independently invented number.
- New whole-project plans validate per-scene duration bounds and project-duration allocation. Respect actual supported duration controls and handle incompatible totals explicitly; never silently round or invent coverage.
- Prepare an application-owned document outline/coverage view from safe local extraction. Keep context bounded, reference trusted section/citation/line locators, and expose omitted or truncated sections as limitations. Do not claim complete coverage from sparse retrieval or from headings alone.
- Request suggestions in the existing educational planning call, with no extra model call just for the list. Do not automatically build every suggested scene.
- Show suggested count/runtime and ordered scene rows with title, objective, duration and source information. Allow review before project approval; enable Build only for the current approved curriculum/package.
- Build accepts only curriculum identity/revision/hash and suggestion ID. Rust resolves the approved contents, creates the normal scene request and preserves exact package/style lineage. Do not trust a frontend-authored generated prompt or file path.
- A build opens the dedicated scene chat and starts scene production using the approved plan, without repeating educational planning. Production/code approvals remain required.
- Persist linkage between the created task and exact suggestion revision. Double-click/reopen opens the existing task rather than silently duplicating it. Reject stale-plan actions; existing scenes remain unchanged when the project plan is revised.
- Keep pedagogical ordering visible. Be explicit about scene/timeline order and preserve manually arranged scenes; do not silently reorder unrelated existing content.

## Interview presentation acceptance criteria

- Show long questions and answers with paragraphs/newlines, a readable line height and safe wrapping for long tokens/URLs/math-like plain text.
- Long answer options are multiline, left/top aligned and fully visible. No ellipsis, clipping, fixed-height squeeze or horizontal overflow at narrow widths.
- Preserve short-option usability, selected/disabled states, focus, keyboard interaction, accessible names and exact answer payloads.
- Retain answered Q&A and orphan-answer history; avoid duplicating the active question.
- Keep the current application visual language. No new dependencies or unsafe HTML/Markdown rendering.
- This is presentation-only: do not change interview question count, question-generation rules, submission behavior, Plan mode or approval gates. Question reduction remains a separate increment.

## Agent ownership

- **Agent 1 — scene_suggestions:** curriculum/task/source schemas; Python planning/retrieval/validation and tests; bounded Rust build command and tests; frontend types/services/App wiring; new `ProjectSceneSuggestions` component/styles/tests. Does not edit `EditWorkspace.tsx` or shared documentation.
- **Agent 2 — interview_layout:** new `PlanningInterview` component/styles/tests, extracting historical transcript and active question UI. Does not edit `EditWorkspace.tsx`, App/backend files or shared UI primitives without parent coordination.
- **Parent:** shared `EditWorkspace` integration, cross-agent contract review, PRD/decision/ledger updates, this reusable prompt, combined verification and final handoff. Agents report proposed APIs early and preserve the other agent's work. Exactly two children; no child fan-out.

## Verification and handoff

- Add meaningful schema/planning/source-coverage tests, host ID/revision/dedup/stale-plan tests, frontend suggestion-action tests and long-question interaction/layout fixtures.
- Run relevant Python/Rust/frontend checks plus mandatory offline charter evaluation when planner prompts change. Include existing native-storyboard regressions.
- Inspect real rendered question/choice layouts at narrow and desktop widths when feasible. State clearly when validation is only jsdom/automated rather than visual or native acceptance.
- Do not spend on live model probes without coordinator approval; do not claim suggestion quality or whole-document teaching coverage from frozen fixtures alone.
- Available Python for this checkout's verification: `C:\Users\Firas\Desktop\Projects\Manim-X\educational-video-studio\.venv\Scripts\python.exe`. This worktree has no local `.venv`. `pnpm desktop` starts the desktop development app; `pnpm dev` is frontend-only.
- Windows sandboxing may block Python temp directories or browser/build child processes. Retry an important sandbox-blocked command with the required escalation rather than calling it an application failure.
- Record final scope, implementation, checks, evidence paths and unresolved limits in `docs/implementation-ledger.md`; create the decision record for any PRD change. No installer, release publication or full-document quality claim unless separately verified.
