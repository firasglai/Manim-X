# project-style-bindings Specification

## Purpose

Give Manim scenes, HTML scenes and exercises one traceable project style while preserving each accepted item's frozen appearance.

## Requirements

### Requirement: One project charter supplies engine-neutral style tokens

The application SHALL resolve semantic colors, typography roles, safe margins and named layout templates from one active project style revision. Layout bounds SHALL use normalized coordinates with x increasing left to right and y increasing bottom to top. Generated scenes SHALL reference named tokens. No chapter or scene style override editor SHALL be introduced. Existing charter revisions SHALL remain readable through a versioned compatibility mapping without rewriting approved artifacts.

#### Scenario: Both engines use the same approved style
- **WHEN** a Manim scene and an HTML scene are generated against one approved style revision
- **THEN** their bindings resolve the same semantic colors, typography roles and layout regions, and each item records the exact style revision and binding identity

#### Scenario: A legacy style cannot be mapped completely
- **WHEN** a required legacy token cannot be resolved safely
- **THEN** the application reports the unresolved role, preserves the stored revision and retained media, and does not silently substitute a different project style

### Requirement: Bindings have deterministic and verifiable identities

The same charter content, target engine, binding-format version and generator version SHALL yield identical binding bytes and identity. Referenced font and background asset identities SHALL participate in the effective binding identity. Generated bindings SHALL contain application-owned style data only and SHALL NOT introduce arbitrary imports, resource paths or execution authority.

#### Scenario: Bindings are rebuilt after reopen
- **WHEN** an unchanged frozen style and its assets are resolved after the project is reopened
- **THEN** rebuilding produces the same binding identity and can reuse media whose other effective render inputs match

#### Scenario: A frozen asset or binding fails integrity validation
- **WHEN** a referenced binding or style asset is missing or has different content
- **THEN** rendering reports the specific integrity failure before cache reuse and retains the previous successful preview under its original identity

### Requirement: Style activation marks older lineage without rewriting it

Activating a project style SHALL mark AI-managed items whose frozen style differs as theme-outdated. Existing source, approvals and media SHALL remain recoverable. New tasks SHALL inherit the active style; existing tasks and follow-ups SHALL retain their frozen style unless an explicit style-update task is accepted. Manual scenes SHALL remain renderable without acquiring fabricated AI lineage. Final video export SHALL retain FR-088's confirmation of the exact active style hash and affected scene IDs.

#### Scenario: A teacher activates another project style
- **WHEN** older Manim and HTML scenes reference the previous style revision
- **THEN** both are marked theme-outdated, remain playable with their old bindings, and can receive explicit single-scene updates

#### Scenario: Export confirmation becomes stale
- **WHEN** the style or affected scene set changes after the teacher confirms theme-outdated export
- **THEN** the host rejects that confirmation and requests a current one without replacing the previous export
