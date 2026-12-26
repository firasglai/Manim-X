# Spec Delta

## MODIFIED Requirements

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
