# render-cache Specification

## Purpose
Reuse successful scene media only for the exact verified engine and effective render inputs,
avoiding unnecessary CLI startup while retaining the last successful preview after failure.

## Requirements

### Requirement: Cached renders identify their engine and every effective render input

Cache identity SHALL include engine ID and version, saved scene source, selected class or HTML entry point,
preview/final mode, effective dimensions, FPS, aspect ratio, encoding preset/CRF and other
output-affecting renderer settings, project asset metadata, frozen style binding and its generator/format and asset identities (H1), and, for HTML, the immutable scene kind, runtime content hash, browser identity/version, approved resource content hashes and capture/clock/encoder adapter versions. Unbound manual/legacy style identity SHALL be explicit. Entries from different
engines or versions SHALL NOT compare equal. Missing/unverified engine identity SHALL NOT
be replaced by a shared placeholder that permits cache reuse.

#### Scenario: The same scene is requested under a different engine or version

- **WHEN** all other inputs match but the verified engine ID or version differs from the
  successful cached render
- **THEN** the request misses the cache and renders with the selected engine, and a failed
  replacement leaves the old preview available under its original identity

#### Scenario: Any output-affecting input changes

- **WHEN** source, class, mode, dimensions, FPS, aspect, encoding settings or asset metadata
  changes while engine identity stays the same
- **THEN** that request misses the cache, and a failure cannot stamp the old output with the
  changed input identity

#### Scenario: A pre-A2 hash lacks engine identity

- **WHEN** a scene has retained media and an old hash that cannot prove the A2 engine/input
  identity
- **THEN** the application treats it as a cache miss without deleting the media or claiming
  that a CE output is a current GX render

#### Scenario: HTML browser or runtime changes
- **WHEN** HTML source is unchanged but the browser build, runtime bytes, binding, capture adapter or approved resource content changes
- **THEN** the job misses the cache without deleting retained media or relabeling it as current

#### Scenario: Only the active project style changes
- **WHEN** the active project style changes without acceptance of a replacement for the scene's frozen style binding
- **THEN** the retained scene uses its frozen binding identity and remains theme-outdated rather than being silently restyled

### Requirement: Cache reuse requires current validation and existing successful media

A cache hit SHALL require current applicable static validation, an exact identity match and
an existing valid successful output. It SHALL avoid starting a render or inspection child.
Preview and final media SHALL remain distinct. Unavailable validation stages SHALL retain
their stated coverage limits and SHALL NOT be presented as a complete check on a cache hit.

#### Scenario: Valid matching preview is reused

- **WHEN** current validation permits rendering and the preview identity and media match
- **THEN** the application reuses that preview without another render/inspection invocation,
  preserving available diagnostics and reporting any degraded validation honestly

#### Scenario: Current static validation blocks a cached scene

- **WHEN** current validation reports a blocking finding even though a matching old video exists
- **THEN** the request returns the structured findings before cache reuse, starts no render
  child and leaves the retained video available without claiming a new successful render

#### Scenario: Cache metadata matches but output is absent or invalid

- **WHEN** a matching cache entry points to a missing or invalid MP4
- **THEN** the application treats it as a miss, and does not emit a cached success or discard
  another retained successful output

### Requirement: Failed replacement cannot overwrite successful media or identity

A new preview or final output and its successful hash SHALL become authoritative only after
the new job succeeds and its expected output is validated and installed. Static rejection,
runtime failure, timeout, cancellation, missing output and installation failure SHALL retain
the last successful preview/export and corresponding identity. An old preview whose inputs
no longer match SHALL remain visibly stale.

#### Scenario: Edited source fails after a successful preview

- **WHEN** source changes and the replacement job fails at validation, execution, timeout,
  cancellation or output installation
- **THEN** the old preview is still playable with its old successful hash and stale state,
  and neither partial output nor the failed request's hash replaces it

#### Scenario: A replacement succeeds

- **WHEN** the new job completes and its expected video is validated and installed
- **THEN** only that successful output receives the new input identity, while any failure
  during installation leaves the previous successful output and metadata authoritative
