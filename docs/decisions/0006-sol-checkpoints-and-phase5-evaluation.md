# Decision 0006: Sol checkpoints and Phase 5 evaluation

Date: 2026-08-04  
Status: Accepted and implemented locally

## Context

Phase 5 must activate the six offline charters without collapsing educational review, production review and later Manim code generation into one opaque model call. It also needs semantic evaluation without requiring live credentials in routine CI.

## Decision

One logical planning run uses two schema-bound Codex CLI checkpoints. The first creates the five educational artifacts and pauses. After the application freezes the approved revisions, the second resumes the captured session UUID and resends those approved artifacts as authoritative context. Session loss starts a fresh production invocation with the same approved package and records the fallback. Targeted stage regeneration always uses a fresh isolated invocation.

Codex runs with the fixed gpt-5.6-sol model, read-only sandbox, ignored user configuration/rules, disabled plugins/apps/MCP servers, explicit output schema and project-local working directory. The initial call uses --sandbox read-only; explicit-session resume uses the equivalent sandbox_mode="read-only" override because Codex 0.146.0 does not expose --sandbox on the resume subcommand. Authentication remains a manual user action. Only CODEX_HOME is retained for the cached ChatGPT session; secrets and provider variables are stripped. Model output is staged under derived cache storage and Rust alone commits immutable project revisions.

Codex structured output uses a strict transport envelope whose contentJson field contains only the serialized content object. The adapter decodes it and validates it against the existing authoritative artifact schema before Rust creates or commits metadata. This preserves the provider-neutral public artifacts while satisfying the Codex structured-output schema subset.

Amended on 2026-12-16 by [Decision 0058](0058-native-storyboard-production-transport.md): Codex production calls that include storyboard use native storyboard content alongside legacy style/scene-spec contentJson, in one strict schema-bound call. Educational planning and the legacy route retain the contract above. Both routes normalize into the same authoritative artifacts and preserve the human gates.

The supported version floor is 0.144.4 rather than the initially proposed 0.141.0. A real 0.141.0 access probe on 2026-08-04 reached the service but returned that gpt-5.6-sol requires a newer Codex release. After the npm CLI was upgraded to 0.146.0, the Windows doctor was hardened to select the newest compatible discovered candidate instead of the first PATH entry.

The Phase 5 evaluation suite has five layers: prompt interpretation, deterministic schema/citation/gate checks, pedagogy, visual feasibility and regression. The existing twelve-case zero-model charter suite remains mandatory. Two live smoke and six release cases are opt-in behind EVS_RUN_SOL_EVAL=1 and run in disposable projects. A separate versioned Sol judge receives no generator trace. Release requires all binary gates, no critical failure, average subjective score at least 0.80, every category at least 0.60 and no unapproved frozen-case regression above 0.10. Two release cases require human audit.

Scene-plan application is a separate confirmed Rust mutation. It reuses existing referenced scenes, creates missing scene records with application-owned placeholder source, preserves unreferenced scenes and does not delete or modify accepted scene code.

## Consequences

- Planning artifacts remain provider-neutral even though the first adapter is Codex CLI.
- Routine CI requires neither login nor a model call.
- Live evaluation has explicit cost/authentication intent and auditable records.
- Phase 5 cannot generate Manim code, ingest files, fetch URLs, perform RAG or repair source.
- Phase 7 remains the only path for model-proposed scene code.

## Affected requirements

FR-060 through FR-069; CH-01 through CH-06; NFR-02, NFR-05 through NFR-11.
