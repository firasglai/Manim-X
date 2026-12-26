# Spec Delta

## MODIFIED Requirements

### Requirement: Cached renders identify their engine and every effective render input

Cache identity SHALL include engine ID and version, saved scene source, selected class,
preview/final mode, effective dimensions, FPS, aspect ratio, encoding preset/CRF and other
output-affecting renderer settings, project asset metadata, and the frozen style binding
identity when a binding applies. That identity SHALL include its generator/format version
and referenced asset content. An explicitly unbound legacy/manual scene SHALL have a
distinct unbound identity, not an invented active-style binding. Entries from different
engines or versions SHALL NOT compare equal. Missing/unverified engine identity SHALL NOT
be replaced by a shared placeholder that permits cache reuse.

#### Scenario: The same scene is requested under a different engine or version
- **WHEN** all other inputs match but the verified engine ID or version differs from the successful cached render
- **THEN** the request misses the cache and renders with the selected engine, and a failed replacement leaves the old preview available under its original identity

#### Scenario: Any output-affecting input changes
- **WHEN** source, class, mode, dimensions, FPS, aspect, encoding settings, asset metadata or the scene's frozen style binding changes while engine identity stays the same
- **THEN** that request misses the cache, and a failure cannot stamp the old output with the changed input identity

#### Scenario: A pre-A2 hash lacks engine identity
- **WHEN** a scene has retained media and an old hash that cannot prove the A2 engine/input identity
- **THEN** the application treats it as a cache miss without deleting the media or claiming that a CE output is a current GX render

#### Scenario: Only the active project style changes
- **WHEN** a newer project style is activated but an existing scene retains its frozen binding
- **THEN** that scene's retained render identity remains based on its frozen binding and the scene is marked theme-outdated rather than silently restyled
