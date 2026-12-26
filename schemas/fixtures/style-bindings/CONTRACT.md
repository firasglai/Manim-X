# H1 style binding contract

Implements tasks 1.1, 1.2, 2.1 and the internal host verification extension for
FR-083/086/087/088, RE-11, NFR-08/09/10, Decision 0063. H0 Windows is measured
and owner-approved in `evals/spikes/papermorph-engine/README.md`. H2 runtime and
visual/device acceptance are outside this contract.

## Versioned source

The immutable approved style artifact remains the source. New content pairs
`tokenVersion: 1` and `tokens` (both mandatory together); camera, pacing, captions
and accessibility rules remain required. Legacy typography/palette/layout fields
are optional on the native branch, still validated if supplied, and never override
native tokens. Historical artifact/envelope versions and legacy fields remain
schema-valid. Unknown versions fail; approved files are never migrated in place.

Tokens contain semantic `colors` (required background/text/primary, plus named
roles), all eight typography roles, four normalized safe margins, named normalized
layout rectangles, and approved font/background asset references. All typography
fields (family, size, weight, color token, line spacing, max width, optional font
asset) participate in the generated data. References must resolve; IDs and asset
paths must be unique. Bounds must be nonempty and within the safe frame. JSON
Schema checks scalar bounds; application validation checks relative bounds and
cross-references. Invalid fixtures identify which failures need semantic validation.

`legacy-style-1` maps the existing palette's background/text and first accent to
background/text/primary, then copies named palette tokens. Conflicting reserved
colors or duplicate names fail. Complete existing typography roles are copied;
missing members of an explicit roles list fail. A historical charter without a
roles list maps display/headline to headlineSize, mathPrimary/mathSecondary to
mathSize, and remaining roles to bodySize, with the legacy font family, normal
weight, text color, line spacing 1, max width 100. A numeric safeMarginPercent
becomes four fractions. Each named composition layout (or full-stage-trace when
absent) maps to that safe rectangle: prose rules cannot supply invented geometry.
Legacy string-list layouts remain readable/schema-valid but fail binding generation
with an explicit unresolved-margin error. `native-1` copies validated tokens.

## Manifest, bytes and identity

The closed `style-binding-manifest.schema.json` fields are:

| Field | Meaning |
| --- | --- |
| schemaVersion | 1 |
| styleRef | Exact artifactId/revision/contentHash of approved frozen content |
| engineKind | manim or html |
| formatVersion | 1 |
| generatorVersion | evs-style-1 |
| compatibilityMapping | native-1 or legacy-style-1 |
| bindingHash | Lowercase SHA-256 of exact generated UTF-8 bytes |
| assets | ID-sorted array of id/kind/path/contentHash references |

`identity = SHA256(canonical(manifest))`. Canonical JSON is sorted-key, compact
UTF-8, no ASCII escaping, no NaN. All hashes are lowercase hexadecimal SHA-256.
Ordinarily the artifact hash is the same canonical hash of its `content`; no hash of the
mutable active style substitutes for frozen lineage. JSON fixtures end in one
newline for readability, excluded from canonical manifest identity. Binding
fixtures are exact byte outputs (including final newline). Manifests pin generator,
format and compatibility versions; unsupported versions fail schema validation.

`style-source-numbers-1` is a style-only immutable-read hash compatibility verifier,
separate from the manifest's token compatibilityMapping. It accepts the declared
content hash only if it matches either the existing parsed canonical content or
sorted compact canonical content retaining original numeric tokens from the saved
JSON. Strings (escaped or literal Unicode) and keys are always canonicalized; only
numeric lexemes are preserved. Duplicate keys, NaN/Infinity and float overflow are
rejected. This preserves historical Rust/Python number spellings without rewriting
stored content, changing declared references, or altering global artifact hashing.
The immutable reader returns a private application-owned verified dict wrapper with
a snapshot hash of the entire parsed artifact. `build_binding` accepts source-number
provenance only from that wrapper and checks its snapshot again; mutation fails even
if the caller recalculates a contentHash. A plain supplied dict still requires its
ordinary parsed canonical hash. JSON fields claiming verification grant no authority.
Manifest identity uses ordinary canonical SHA-256; manifests have no float fields.

Manim output contains only literal assignments to COLORS, TYPOGRAPHY, SAFE_MARGINS,
LAYOUTS and ASSETS in `evs_style.py`; normalized x-right/y-up bounds remain data.
The persistent agent never imports or executes it or scene source. Static import
support is limited to `from evs_style import` the five names (aliases allowed),
with no wildcard, relative import, or general module import. `binding_stub()`
provides a static type surface without reading generated data.

HTML emits `evs_style.css`, all `--evs-color-NAME` colors, each typography role's
`--evs-font/size/weight/text-color/line-spacing/max-width-ROLE`, four
`--evs-margin-EDGE` percentages, `--evs-asset-ID` local URLs, and layout
left/top/width/height percentages. Top is `(1-yMax)*100`, height is
`(yMax-yMin)*100`; x is unchanged. Eight decimal places are deterministic. Fonts
with an approved fontAsset also emit bounded @font-face rules.

Papermorph aliases were checked against the actual pinned source:
[engine/book.css at d4b436b8](https://github.com/DozenTwelve/Papermorph/blob/d4b436b8/engine/book.css).
It documents page/board/panel/edge/chalk/dim/faint/task/quiz/good/bad/on-fill/rule/
track/track-ask/bar-edge/hover/veil and math-font. It does not document bg/fg/accent.
An explicitly matching color name wins; good uses success, bad uses error, dim uses
muted, panel uses surface, edge uses border, on-fill uses onFill when present.
Fallbacks for older palettes are:

| Source color | Runtime aliases |
| --- | --- |
| background | page, board, panel, on-fill, rule, track, track-ask, bar-edge, hover, veil |
| text | chalk, dim, faint, edge |
| primary | task, quiz, good, bad |
| mathPrimary fontFamily | math-font |

These fallbacks preserve source palette values; they do not invent distinct success
or error colors. Runtime storage/progress/caption settings and non-color vignette
are not style token aliases. H1 generates data only and claims no browser acceptance.

## Assets, frozen resolution and staging

Asset paths are bounded project-relative `assets/fonts/...` or `assets/images/...`
with type-appropriate ttf/otf/woff/woff2 or png/jpg/jpeg/webp extensions. Absolute,
network, traversal, backslash, URL query/fragment and drive/stream syntax fail.
Realpath containment rejects escaping symlinks; actual content must match its hash.
Frozen visualPreset background references are included with their original identity
and expected preset/manifest-hash path. Missing or changed assets fail before reuse.
Staging verifies the manifest, binding hash, exact asset set and content before any
write, then preflights destination containment. It writes only in a caller-owned job
directory. This is not a transaction for arbitrary disk failure; retained approved
source/media are not staging destinations.

There is no long-lived canonical binding reference in H1. Every verification/render
rebuilds from the saved frozen charter and current approved asset bytes. Per-job paths
are `<job_root>/evs_style.py` (Manim) or `<job_root>/evs_style.css` (HTML),
`<job_root>/style-binding.json`, and each `<job_root>/assets/...` resource. Existing
unreferenced scratch job files are replaced only after input integrity preflight;
they are not cache inputs. No request accepts a persisted binding path whose corrupt
bytes could be silently ignored. The render worker owns recording manifest/identity
in job evidence and preserving successful media outside these staging destinations.

`scene_binding(scene_path, engine_kind='manim')` resolves project.json scene codePath
and its immutable planning/project-style/revisions/ID/NNNN.json reference. No frozen
reference means explicit manual/legacy unbound (`None`), never active-style adoption.
`StyleBinding` exposes manifest/data/assets/identity. Existing exported baseline
resolve_tokens/build_binding/scene_binding/stage_binding/binding_stub/
binding_import_allowed signatures remain unchanged.

## Host-internal verifyStyleBinding protocol

Closed request schema: `style-binding-request.schema.json`.
Required fields: projectPath (host-resolved canonical absolute project root),
sceneId (1..128 ASCII identifier characters), exact frozen styleRef, and explicit
engineKind (manim/html). No codePath, active style, asset path or command is accepted.
The saved scene is located by ID; duplicate/missing IDs, unbound scenes, mismatching
reference/engine/project identity and escaping or missing codePath fail. Code paths
are bounded `scenes/NAME.py` or `scenes/NAME.html`. Missing saved engineKind means
legacy manim. Scene code is never read or executed. Only the saved approved frozen
revision and its verified assets supply binding inputs.

Success uses existing JSONL `completed` with a closed result from
`style-binding-result.schema.json`: `{manifest, bindingUtf8, identity}`. Failure
uses `failed` with category `STYLE_BINDING_INVALID` and a message bounded to 2048
characters. No asset bytes are returned. The method performs no writes, provider
calls, scene execution or render-child work. The host must independently validate
the result schema, reference/engine, UTF-8 binding hash, canonical manifest identity
and its own approved asset paths/content. Renderer validation before cache lookup
is independent: a prior protocol proof never bypasses current integrity checks.

Bounds: 8 MiB per JSON document, 10,000 saved scenes, 64 assets (including preset
background), 32 MiB per asset, 64 MiB total assets, 1 MiB binding UTF-8 bytes. The result
schema's character bound is additionally enforced as a byte bound by generation.
The project root is a trusted host input; this internal method is not exposed as
frontend filesystem selection authority.

## Fixture and test evidence

legacy/native JSON are approved frozen artifacts with real content hashes.
For each, manim/html manifest, identity and exact generated binding fixtures are
shared across Python and Rust tests. verify-manim/html request/result fixtures
document the protocol (the example absolute root is illustrative). The fixture
font contains explicitly labeled integrity-test bytes, not a real renderable font;
no typography/render acceptance is inferred from it. Invalid fixtures cover schema
and semantic errors, with expectations in invalid-cases.json.

Native approved content contains Unicode and fractional coordinates; the dedicated
python-canonical-roundtrip.json additionally fixes UTF-8 (including supplementary
Unicode), decimal fractions, integral floats, negative zero and exponent formatting
for comparison with Rust-owned numeric fixtures. Python and Rust shortest-float
spellings can differ; historical content hashes must retain their original meaning.

`source-numbers.json` is an approved-artifact fixture using source numeric spellings
and a hashed integrity-only preset background; source-numbers.expected.json records
both parsed and source-number hashes. Neither the fixture font nor that background
is intended for rendering. The independently Rust-generated fixture is
`apps/desktop/src-tauri/fixtures/style-source-numbers.rust.json` (artifact,
canonicalContent, numberCasesCanonical, verifier). Python tests consume that exact
file through the immutable reader, build both engines, verify literal and escaped
Unicode, preserve its declared reference and saved bytes, and compare the Rust
canonical number tokens under `style-source-numbers-1`. Rust owns fixture generation
and its reciprocal checks; there is no broader artifact-format migration.

Rebuild: `.venv/Scripts/python.exe schemas/fixtures/style-bindings/rebuild.py`.
Targeted check: `.venv/Scripts/python.exe -m pytest renderer/tests/test_style_bindings.py renderer/tests/test_agent.py -q`.
Tests compare exact regenerated bytes/identities, literal-only module ASTs,
complete CSS fields and y-up conversion, legacy preservation/unresolved roles,
schema/version/path/artifact rejection, asset content and realpath containment,
staging preflight integrity, frozen lineage despite active-style changes, closed
protocol schemas, bounded reads/results and read-only JSONL success/failure.
