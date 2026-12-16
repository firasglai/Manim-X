# Decision 0058: Native storyboard content in Codex Checkpoint 2

Date: 2026-12-16  
Status: Accepted; implemented and live transport probes passed locally

## Context

Decision 0006 serializes every artifact content object into `contentJson` so the Codex transport avoids unsupported schema composition. Its string check cannot constrain the nested storyboard structure. The 2026-12-15 spike proved that a closed inline storyboard content object works on Codex CLI 0.177.4 with gpt-6.1-sol/medium. A full native scene-spec contract has not been proved; its open-ended object specifications require separate work.

## Decision

Amend Decision 0006 and PRD section 22.3 for Codex production calls that include storyboard output. One schema-bound call uses `planning-production-native-storyboard.schema.json`: a required top-level `storyboard` artifact with native `content`, plus the existing `artifacts` array restricted to style-charter/scene-spec `contentJson`. There are no references, unions of artifact shapes, `allOf`, or conditionals in this transport. Every object is closed and all declared fields are required.

Every shot includes nullable `formulaId`; null is removed before authoritative artifact validation and hashing, while actual formula IDs are preserved. The adapter validates the selected wire schema before normalization, then materializes all artifacts through the existing content, citation, chain, timing, style reuse, safety and review paths. No provider output commits project revisions or approves a gate.

The new route is enabled by default after the combined bootstrap/reuse probes passed. `EVS_CODEX_NATIVE_STORYBOARD=0` in the agent's environment restores the legacy transport for subsequent jobs. The host-owned choice is frozen once per job, including explicit-session fallback, and recorded as `outputTransport: production-native-storyboard-v1` in both successful and failed execution records and in the invocation hash. It is not a frontend option and is not forwarded to the model child. Native production artifacts record `phase5-v14-native-storyboard`; educational/interview prompt provenance remains v13.

Educational/interview/code calls, targeted style-charter/scene-spec regeneration, and the Claude adapter retain their existing contracts. Targeted storyboard regeneration uses the native field and an empty legacy array. Historical records and the legacy decoder remain readable. Automatic parse retries and split production jobs are deferred because both same-call probes passed.

## Verification and limits

The [reproducible probe](../../evals/spikes/codex-native-content/production_probe.py) uses the real production prompt and charter context with fixed synthetic regression contents. Bootstrap passed in 39.052 s; reuse passed on the same explicit Codex session in 17.831 s. Both CLI exits were 0, canonical materialization passed, and every resulting artifact remained `needs_review`. Exact inputs/outputs are under `.artifacts/codex-native-content/production-{bootstrap,reuse}`; retained [bootstrap](../../evals/spikes/codex-native-content/evidence/production-bootstrap.json) and [reuse](../../evals/spikes/codex-native-content/evidence/production-reuse.json) reports include schema/prompt hashes, argument arrays, usage and raw proposals.

This proves transport and canonical fixture reproduction, not free-form pedagogical quality, lower production failure rates, visual output, native desktop acceptance or measured cost savings. The persistent agent executed no scene code. Stage 0 interview question reduction and Claude pricing/integration remain separate increments.

## Affected requirements

PRD section 22.1-22.3; FR-060, FR-064-069; CH-05/06; NFR-05, NFR-09-11. The eight artifact types and two human approval gates are preserved.
