# Offline specialist charter drafts

These six provider-neutral charters are product-owned working drafts for pre-code educational planning. The manifest freezes each document version, SHA-256 hash, order, allowed inputs, artifact outputs, prerequisite gate and a capability set in which filesystem, network, shell, tools, approval, provider selection and code generation are all disabled.

`renderer_agent.planning.charters` assembles a deterministic stage request from exact artifact revisions and performs no model call. The frozen JSONL rehearsal covers valid assembly plus schema/content failures, citation integrity, stage ordering, stale inputs, missing approval and forbidden capabilities. Its JSON report records `modelCalls: 0`.

This verifies contracts, ordering, hashing and evaluation plumbing only. It does not measure prompt quality or semantic model quality. Charter wording may be revised later through prompt engineering while the manifest and artifact contracts remain stable. Live Codex/Sol integration belongs to a separate phase.

For a working map of the six specialists, the Phase 7 composer, Plan-mode interview and the current prompt versions, see [`docs/agent-pipeline.md`](../docs/agent-pipeline.md).

`07-manim-scene-composer.md` is not a seventh pre-code stage and is intentionally absent from `manifest.json`. Phase 7 registers it separately in `scene-composer-manifest.json`; it consumes the complete approved eight-artifact chain and returns a reviewable code proposal without execution or file access.

`08-html-scene-composer.md` is the HTML sibling of charter 07. It is hashed under `htmlComposer` in the same composer manifest and is selected only when the frozen task engine is `html`.

`09-exercise-composer.md` writes the questions, answer keys and grading rules of an interactive exercise (Decision 0062). It is hashed in its own `exercise-composer-manifest.json`, returns content only and never HTML or code.
