# Spec Delta

## MODIFIED Requirements

### Requirement: Dependency readiness follows the selected engine

Setup and dependency checks SHALL report the selected engine identifier, detected and required version, Python compatibility, FFmpeg availability and agent support readiness consistently. ManimGX readiness SHALL require its supported engine/tool/package set and a successful install-time device result; ManimCE availability alone SHALL NOT satisfy a ManimGX selection. The current managed Python 3.13 baseline SHALL NOT be silently upgraded to 3.14; Python below ManimGX's >=3.13 requirement SHALL be rejected. Manim rendering SHALL stay disabled when its active runtime is unready. HTML readiness SHALL additionally verify the supported browser build, pinned runtime, mandatory static policy and offline capture adapter for HTML jobs. Missing HTML components SHALL NOT disable an otherwise ready Manim render; an HTML request SHALL NOT bypass interpreter/support verification or silently use a system browser. Initial setup retains the existing verified Manim-support baseline.

#### Scenario: Active ManimGX environment is complete
- **WHEN** the host and agent check the verified ManimGX environment
- **THEN** both identify ManimGX 0.1.1 and compatible Python, agree on readiness, and do not require the `manim` module

#### Scenario: Only the other engine or an unsupported Python is available
- **WHEN** ManimGX is selected but only ManimCE, an unsupported engine version or Python below 3.13 is available
- **THEN** readiness is false, the screen identifies the mismatch, and rendering remains disabled rather than silently starting a different interpreter

#### Scenario: Host and agent disagree
- **WHEN** the host selection and the agent's detected engine identity or required dependencies disagree
- **THEN** the application treats the runtime as unready and reports the disagreement instead of enabling rendering from either result alone

#### Scenario: Optional HTML components are missing
- **WHEN** Manim readiness is true but the supported HTML browser or runtime is unavailable
- **THEN** Manim rendering stays available, HTML rendering is unavailable with bounded repair guidance, and no runtime is silently downloaded or substituted

#### Scenario: HTML isolation fails verification
- **WHEN** browser launch or resource containment fails its readiness probe
- **THEN** HTML is reported unready with the measured reason and a render request cannot bypass that result
