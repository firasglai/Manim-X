# Spec Delta

## ADDED Requirements

### Requirement: Retired engine names are reported with their replacement

For ManimGX, the static gate SHALL report each use of a name the pinned engine marks deprecated as
`CODE_DEPRECATED_API`, with its source line and the engine's own replacement text. The finding SHALL be a warning,
because such code was measured to render. A name absent from the pinned engine SHALL keep its existing blocking rule.

#### Scenario: Retired alias still renders
- **WHEN** a scene uses `ApplyMethod` or `MovingCameraScene` on ManimGX 0.1.1
- **THEN** the result carries a `CODE_DEPRECATED_API` warning naming the current API and the render may proceed

#### Scenario: Name no longer exists
- **WHEN** a scene uses `ShowCreation`
- **THEN** the gate reports the existing blocking unknown-name finding
