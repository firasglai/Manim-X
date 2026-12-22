# Tasks

Implementation gate: H0 runtime evidence and the owner-approved engine choice. All boxes
below describe future implementation; creating these documents completes none of them.

## 1. Schemas

- [ ] 1.1 Add the versioned neutral-token branch to `schemas/style-charter.schema.json` and `schemas/style-binding-manifest.schema.json`; verify valid legacy/new fixtures and invalid bounds, token values and asset references.
- [ ] 1.2 Document binding identity and compatibility mapping beside the schemas; verify the documented fields match the cross-process fixtures.

## 2. Python agent

- [ ] 2.1 Implement deterministic binding generation and legacy mapping against `style-binding-manifest.schema.json`; verify byte equality after rebuild, explicit unresolved-role errors, safe y-axis conversion and forbidden-path rejection.
- [ ] 2.2 Stage frozen bindings before cache lookup and extend the hash; verify binding/generator/asset changes miss the cache while an unrelated active-style change preserves a scene's frozen identity.
- [ ] 2.3 Update both presets and the Manim composer/gate's bounded binding support; verify existing preset renders, token references and rejection of arbitrary binding imports, and document the authoring contract.

## 3. Rust host

- [ ] 3.1 Resolve and verify frozen style lineage with `style-binding-manifest.schema.json`; verify corrupted bindings preserve previous media and failed writes leave the accepted revision authoritative.
- [ ] 3.2 Extend theme-outdated collection across the scene engine branch while retaining FR-088 confirmation; verify both engines, manual scenes, stale confirmations and existing-task inheritance.

## 4. Frontend

- [ ] 4.1 Reuse existing theme-outdated indicators and explicit update actions; verify no per-scene style override control appears and export confirmation names the current affected scenes.

## 5. Docs and integration evidence

- [ ] 5.1 Reconcile Decision 0063 and the style/cache documentation with implemented contracts; verify their schema references and legacy migration behavior.
- [ ] 5.2 Run `pnpm check` with the repository `.venv` on PATH, and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-engine-neutral-project-style --strict --no-interactive` and record actual outcomes.
- [ ] 5.3 Update `docs/implementation-ledger.md` with FR-083/086/087/088, Decision 0063, H0 provenance and actual binding, cache and rendered-preset verification; distinguish unverified HTML/device behavior.
