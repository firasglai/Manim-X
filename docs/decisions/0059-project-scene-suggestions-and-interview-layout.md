# Decision 0059: Project scene suggestions and readable interview messages

Date: 2026-12-16  
Status: Accepted; implemented locally and automatically verified; live planning quality and native end-to-end acceptance pending

## Context

Decision 0047 delivers a reusable project educational package but deliberately leaves B3, an ordered curriculum scene breakdown, unimplemented. Users still translate curriculum acts into scene prompts by hand. Attached TeX can contain many sections, while current lexical retrieval supplies only twelve chunks within a 24,000-character model-context budget. Sparse excerpts cannot establish complete document coverage.

Separately, long interview questions and choices are squeezed into compact chat/status/button layouts. This is a presentation defect rather than a reason to change the interview's question-generation or approval behavior.

## Decision

Extend the existing curriculum artifact with an ordered `suggestedScenes` collection for newly generated whole-project plans. Historical curricula and ordinary scene educational planning remain readable. Each suggestion carries a stable ID, title, objective, estimated duration, curriculum-act lineage and trustworthy source-section locators. The collection determines the displayed count; its durations sum exactly to the agreed project runtime. Scene suggestions are requested in the existing educational model call, with no ninth artifact or automatic all-scenes generation.

Safe local source preparation supplies an application-owned section outline and explicit coverage/truncation information within the existing context budget. Planning validation distinguishes covered, omitted and unavailable source sections. The UI exposes coverage limitations instead of claiming that all source content was read or taught. A selected scene may retrieve relevant excerpts from the same already approved TeX internally, without accepting a new scene attachment or replacing the immutable educational source pack.

Section identity includes each occurrence's line range, so repeated heading text does not merge separate sections. The v2 safe extractor fixes sibling-heading paths and gives the derived cache a new extractor identity; historical evidence remains readable. Outline and excerpts share the existing 24,000-character source-context budget. Raw ranked chunks remain in immutable verification evidence but are not redundantly copied into model prompts. Suggested-scene retrieval accepts optional host-resolved `requestedSections`, validates them against the approved checksum/outline, and constrains candidate chunks to those section ranges.

Project chat displays ordered suggestion rows and the recommended count/runtime. Building is enabled only for the current approved project educational package. A bounded Tauri command accepts curriculum identity, revision/hash and suggestion ID; Rust resolves the authoritative content, creates or reopens the linked task, and starts the existing scene production workflow. The task retains the exact suggestion/package lineage, prevents accidental duplicate builds and rejects stale-plan actions. Existing scenes are not rewritten when a plan changes. Pedagogical suggestion order is explicit; existing manually arranged timeline content is preserved.

Suggested scene durations may be host-resolved integers between 5 and 60 seconds so valid project totals do not require silent rounding. Ordinary new-scene composer duration choices remain unchanged. Build scene starts production directly from the complete approved suggestion, with the existing production review, code review and isolated render boundaries intact. A specialist never approves its own work.

Long interview text moves into a focused reusable presentation component: preserved newlines, readable spacing, safe wrapping and multiline, fully visible choices. Answer payloads, history, selected/disabled states, keyboard controls and accessibility remain unchanged. No HTML injection, new Markdown interpreter, question-count reduction or interview-policy change is introduced.

Whole-project generation records `phase5-v15-scene-suggestions`; ordinary educational/interview prompts remain `phase5-v13-project-preset` and native Codex Checkpoint 2 remains `phase5-v14-native-storyboard` unless its instructions require a separately recorded update.

## Ownership and verification

Exactly two specialist agents implement disjoint scopes. The scene agent owns data/source/host contracts, task creation, App/service wiring and the new suggestion panel. The interview agent owns extracted interview components, styling and focused tests. The coordinator owns shared EditWorkspace integration, documentation and combined verification. The reusable task prompt is [scene-suggestions-and-interview-layout.md](../tasks/scene-suggestions-and-interview-layout.md).

Validation must cover duration allocation, source locators/coverage, approved revision identity, idempotent task links, stale actions, normal human gates and full long-text interaction. Visual checks, fixture-based workflow tests and live pedagogical quality are separate evidence; a model/schema/build pass is not proof of whole-document teaching quality or final visual quality.

Verified locally: 207 frontend regressions, TypeScript, lint (one existing SequenceWorkspace Fast Refresh warning) and the frontend production build; 215 combined Python regressions plus 32 targeted source/request/schema checks after the final section-range constraint; all 190 Rust library tests, strict all-target/all-feature Clippy and Rust formatting; all 12 frozen charter cases with zero model calls. The initial sandboxed Rust run passed 189/190 because child termination was denied in an unchanged timeout test; its isolated outside-sandbox rerun passed in 1.07 seconds, followed by all 190 tests passing outside the sandbox.

Actual Edge component rendering at 360px and 1080px verified no horizontal overflow, clipped long choices or JavaScript errors, and working selection/submission. Local [screenshots and metrics](../../output/playwright/interview-layout/) are component evidence, not a full native desktop acceptance run. Frontend/Python/charter reports are in `.artifacts/frontend-scene-suggestions.json`, `.artifacts/scene-suggestions-python.xml` and `.artifacts/scene-suggestions-charters.json`. No paid model probe, real lesson-generation benchmark, new native installer or release publication was performed. Existing plans must be revised/regenerated to acquire suggestions; historical approved packages are not rewritten.

## Affected requirements

FR-060, FR-061, FR-062, FR-064-069, FR-075-081, FR-084, FR-092, FR-129; CH-03/05/06; LTX-05/07/09; NFR-03/05/08-11. This implements the bounded B3 scene-breakdown slice while preserving the eight artifact types, both human gates and the React -> approved Tauri -> local Python -> isolated scene subprocess architecture.
