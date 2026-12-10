# 0048: Source-derived visual preset packages, authoring slice

Date: 2026-11-18

Status: Accepted; data packages authored. Project/runtime integration deferred.

Affected requirements: FR-083–FR-088, FR-096–FR-097. FR-129's independent
educational package remains unchanged.

## Decision

The user explicitly requested two reusable visual presets derived from supplied
local videos before implementing project selection. Introduce `presets/` as
source-controlled authoring data with background assets, style-charter content,
rendering recipes, generation guidance, evidence and content hashes.

This is a new bounded change after Decision 0039. It does not resurrect the old
starter-code catalog, template commands, retired project metadata or reference
tokens. No executable scene source is shipped in a preset. Application code,
project schemas, provider prompts and renderer dispatch are not changed here.

The existing style-charter schema cannot encode background assets, font slant,
effects or pixel calibration completely. Keep its valid content unchanged as a
contract and place those details in a separately named render recipe. Do not
claim the current runtime consumes those sidecar fields. Activation, verified
asset copying, project metadata and native calibration form the next increment.

## Fidelity

Store measured, inferred and unresolved properties distinctly. Preserve local
source hashes and timestamps. Extract backgrounds rather than inventing them;
document the light plate's small foreground cleanup. Fonts are candidate matches
tested against glyph masks, not asserted recovered metadata. Background stills
do not replicate source grid motion. Newly typeset sample images are calibration
previews, not native render evidence. Exact-clone acceptance remains open until
engine-specific generated scenes have been compared with the reference.

## Future activation boundary

One chosen package must become one immutable project style revision, alongside
the independent approved educational plan. The host resolves IDs and hashes,
copies approved assets into the portable project and validates engine/font
support. Production approval freezes the chosen revision; new scenes reuse it.
Updating a catalog package does not mutate existing projects. Changing project
style follows FR-087/FR-088's explicit restyle and export-mismatch behavior.
No new approval is invented by this authoring tool.
