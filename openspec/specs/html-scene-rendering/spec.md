# html-scene-rendering Specification

## Purpose

Render locally authored HTML scenes into repeatable video using isolated browser execution and the existing scene queue and export controls.

## Requirements

### Requirement: HTML scenes use a pinned offline runtime and deterministic clock

An HTML scene SHALL use a verified, locally bundled runtime and only approved, content-identified local resources. Its beats and actions SHALL have explicit finite timing, work without audio and derive their animation state from a scene-local clock that can be sought directly. Rendering SHALL wait for approved fonts, math layout and the requested frame state before capture. Uncontrolled wall-clock, random or remote inputs SHALL NOT determine output. A runtime choice SHALL remain provisional until H0 demonstrates its required gates.

#### Scenario: A silent scene is rendered repeatedly
- **WHEN** the same scene and effective renderer inputs are exported twice in the same verified environment
- **THEN** both outputs have identical decoded frame content and declared duration without requiring a narration clip

#### Scenario: An asset or frame cannot become ready
- **WHEN** a required resource is missing, a timing value is invalid or a requested frame fails to settle before its deadline
- **THEN** the job fails with bounded evidence, installs no partial output and leaves the last successful preview intact

### Requirement: Generated code has bounded execution and resource access

Generated HTML and JavaScript SHALL execute only inside an isolated browser render process or a separately sandboxed HTML preview. It SHALL NOT execute in the persistent agent or the desktop's main origin. Render content SHALL have access only to the job's approved resource manifest and the pinned runtime; network, unrelated local files, persistent browser profiles, application credentials and native IPC SHALL be unavailable. If the required containment cannot be established, execution SHALL be refused rather than weakened.

#### Scenario: A scene requests an unapproved resource
- **WHEN** scene code attempts a network request, local-file traversal or native application access
- **THEN** the applicable policy rejects the request, execution or render fails safely as appropriate, and no unapproved content is supplied to the scene

#### Scenario: The browser cannot start with required isolation
- **WHEN** the configured platform cannot establish the required browser and resource containment
- **THEN** HTML readiness is false and rendering reports the isolation limitation without using an unrestricted launch

### Requirement: HTML output participates in ordinary video export

Saved HTML scenes SHALL render through the existing FIFO queue to 854 by 480, 15 FPS preview and the project's validated final dimensions and 24, 30 or 60 FPS. Validated MP4s SHALL be normalized and assembled with Manim clips without changing slot, soundtrack, transition or final H.264/yuv420p behavior. Runtime, browser, effective capture settings and frozen style identity SHALL be auditable render inputs. This iteration SHALL NOT embed Manim-generated components inside an HTML scene.

#### Scenario: A lesson exports mixed scene engines
- **WHEN** saved Manim and HTML scenes all have successful final renders
- **THEN** the application exports one video in scene order with the existing slot, transition and soundtrack behavior

#### Scenario: One HTML render is cancelled
- **WHEN** cancellation or timeout occurs during capture or encoding
- **THEN** the entire job process tree is stopped where possible, the outcome is cancelled or timed out, and neither partial media nor its hash is installed
