# Project style binding contract

H1 is implemented under `add-engine-neutral-project-style`.
This document describes its required boundary; the implementation ledger records
verification and completion separately. Requirements: FR-083/086/087/088,
RE-11 and NFR-08/09/10; [Decision 0063](decisions/0063-one-project-style-for-every-engine.md).

## Frozen style and compatibility

A scene's accepted style reference identifies an immutable charter by artifact ID,
revision and content hash. Binding resolution uses that reference. Activating a new
project style changes the inheritance for later tasks and marks older AI-managed scenes
theme-outdated; it does not replace their style reference, source or successful media.
An existing task or code follow-up retains its original style until an explicit update
is accepted. Manual scenes without style lineage remain explicitly unbound.

New style content pairs `tokenVersion: 1` with engine-neutral `tokens`. Historical
approved revisions remain unchanged and are mapped in memory by a named compatibility
version. Required roles that cannot be resolved produce an error identifying the role.
Unknown token versions are rejected rather than interpreted as legacy content.

`style-source-numbers-1` handles historical Python/Rust differences in JSON number
spelling at the immutable style-read boundary. It accepts the declared hash only when
it matches either the existing parsed canonical content or sorted compact content
preserving the original numeric tokens. Strings and object keys remain canonicalized.
Duplicate keys and nonfinite numbers are rejected. Stored artifact bytes and references
are unchanged; this is not a new global artifact-hash format. Verified-read provenance
must detect later mutation and cannot be supplied by a JSON property claiming approval.

The token contract covers semantic colors, typography roles, safe margins, named layout
templates and content-hashed font/background assets. Layout coordinates are normalized
to 0..1, with x increasing to the right and y increasing upward. Adapters own coordinate
conversion; generated source must not invent a competing coordinate convention.

## Binding identity

The application produces a data-only Manim constants module and an HTML CSS binding.
Bindings are regenerated from frozen charter and asset inputs and staged in owned job
directories. Prior job files are not canonical style inputs or accepted-media destinations.
Staging verifies manifest, binding bytes, exact asset set/content and path containment
before writes; a later invocation does not trust a previous job's module or manifest.
The binding manifest records:

| Field | Meaning |
| --- | --- |
| `schemaVersion` | Manifest wire format |
| `styleRef` | Exact charter artifact ID, revision and content hash |
| `engineKind` | Manim or HTML adapter |
| `formatVersion` | Binding data format |
| `generatorVersion` | Application-owned generator version |
| `compatibilityMapping` | Native token or historical mapping version |
| `bindingHash` | SHA-256 of the emitted binding bytes |
| `assets` | Approved asset roles, project-relative paths and content hashes |

The [manifest schema](../schemas/style-binding-manifest.schema.json),
[token schema](../schemas/style-tokens.schema.json) and cross-process fixtures are
authoritative for exact value bounds and required fields. Neither a manifest nor a binding carries shell, network, native IPC
or arbitrary module-loading authority. Validation does not execute a generated module.

## Rendering and cache preservation

Resolve frozen style lineage, verify its content and asset hashes, and stage the required
binding and resources before cache reuse. The effective binding identity joins the
existing source, class, engine/version, mode, dimensions, frame rate, encoding settings
and asset metadata. An unbound scene uses a distinct unbound identity. A change to the
active project style alone cannot replace a retained scene's frozen binding identity.

A missing or corrupt frozen resource must report an integrity failure and preserve the
last successful media and its identity. A failed render or failed installation cannot
make the new hash authoritative. Older media without proof of the current identity
remains available as retained media and is treated as a cache miss.

## Native and authoring boundaries

React supplies project/scene/task IDs through approved Tauri commands. Rust owns project
paths, approved revision validation, theme-outdated collection and the exact active-style
hash/affected-scene export acknowledgment. The local Python agent owns binding generation,
static policy and the isolated render queue. Scene code executes only in a render child.

Host preflight uses the read-only internal `verifyStyleBinding` method. Its
[request schema](../schemas/style-binding-request.schema.json) accepts only the host-owned
canonical project root, saved scene ID, exact frozen style reference and engine kind.
The [result schema](../schemas/style-binding-result.schema.json) returns the manifest,
binding as UTF-8 data and canonical manifest identity. Rust checks schemas, frozen
lineage, binding/manifest hashes and actual approved assets. Python checks the same
frozen inputs again before cache reuse. The method neither launches a model/render child
nor writes project state; it is not exposed as a new frontend command.

Composer binding support must be restricted to application-owned constant exports.
Arbitrary binding modules, submodules, relative imports and wildcard imports do not gain
authority from this support. The static checker receives an application-owned data
surface rather than executing a generated binding.

H1 establishes the shared contract and Manim integration. HTML scene creation/rendering
belongs to H2, HTML composition to H3 and exercises to H5. H1 checks do not establish
browser containment, HTML/device acceptance or cross-engine visual equivalence.
