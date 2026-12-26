# engine-dependency-readiness Specification

## Purpose
Make first-run setup, the persistent agent and the dependency screen agree on the verified active local engine, with clear failure feedback and no frontend authority over runtime paths.

## Requirements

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

### Requirement: ManimGX needs no LaTeX installation

On the ManimGX path, setup and dependency checking SHALL neither probe for a LaTeX executable nor require or install a LaTeX distribution. Bundled font packages SHALL provide the measured typesetting prerequisites. CE fallback SHALL retain its existing optional LaTeX check and guidance; absence SHALL NOT be presented as proof that every CE math scene can render.

#### Scenario: No LaTeX tools exist on a ManimGX machine
- **WHEN** ManimGX setup and dependency checks run with no LaTeX distribution installed
- **THEN** no LaTeX executable probe runs, no missing-LaTeX warning is shown for ManimGX, and readiness depends on the actual ManimGX prerequisites

#### Scenario: CE fallback lacks optional LaTeX
- **WHEN** CE is active and no LaTeX executable is found
- **THEN** dependency feedback identifies LaTeX as optional for CE and explains that CE scenes needing it require installation, without claiming fallback guarantees all mathematical content

### Requirement: Setup reports probe and fallback states truthfully

The setup stepper SHALL distinguish engine installation, device probing, fallback provisioning, verification and terminal outcomes. It SHALL identify the active engine and preserve the fallback explanation in the normal dependency/status view after setup closes. Completion SHALL mean that the activated runtime passed verification, not merely that packages downloaded. Probe failure, cancellation and fallback failure SHALL remain distinguishable.

#### Scenario: CE succeeds after a failed device probe
- **WHEN** the stepper finishes fallback verification
- **THEN** it identifies CE as the active engine, retains the failed ManimGX probe result and reason, and shows fallback success without portraying the device probe as passed

#### Scenario: Verification fails after packages installed
- **WHEN** downloads finish but device or dependency verification has not succeeded and fallback has not completed
- **THEN** setup does not show a ready terminal outcome, the relevant failure or in-progress stage stays visible, and the user can retry, repair or cancel as appropriate

### Requirement: Interpreter resolution cannot bypass verification

The persistent agent SHALL start only with an interpreter verified for the host-selected engine and supported version. Explicit override, managed, development and system candidates SHALL be subject to the same engine checks. A legacy managed CE environment SHALL remain available without being relabeled as ManimGX or destructively migrated; missing or invalid selection SHALL require explicit setup recovery rather than an unverified fallback.

#### Scenario: A selected fallback and a different system engine coexist
- **WHEN** a verified CE selection exists alongside a system or development ManimGX installation
- **THEN** the agent resolves CE consistently with the recorded selection and does not let the other interpreter override it silently

#### Scenario: An override or legacy environment is unverified
- **WHEN** an override, old `runtime/venv` or system candidate lacks the selected engine's version, required packages or device evidence
- **THEN** it is rejected for that selection, its contents remain unchanged, and actionable setup status is returned instead of launching it through an unprobed retry path

### Requirement: Runtime setup respects local process and path boundaries

The frontend SHALL receive bounded engine identifiers, versions, component states and sanitized guidance, and SHALL NOT select runtime roots, interpreters, probe source or output paths. Rust SHALL own runtime and project path resolution. The application SHALL expose no arbitrary shell or filesystem command. Probe scene code SHALL execute only in an isolated child with argument-array invocation, filtered environment, timeout and cancellation, never inside the persistent agent. Diagnostic logs SHALL be accessible through a bounded application-owned action without exposing host paths in frontend payloads.

#### Scenario: Setup and diagnostics are requested normally
- **WHEN** the frontend requests setup status or opens the latest provisioning log
- **THEN** the host resolves its own runtime and log locations and returns path-free status, while all probe content and output stay local to application-owned temporary storage

#### Scenario: A caller supplies paths or probe code
- **WHEN** a caller tries to supply a runtime root, interpreter path, engine outside the supported identifiers, output root, shell text or probe source through the frontend commands
- **THEN** the host rejects the request without launching a process or writing caller-selected files

#### Scenario: An isolated probe crashes or prints non-protocol output
- **WHEN** a device probe crashes or writes arbitrary stdout and stderr
- **THEN** the application captures that output as local diagnostic evidence, leaves the persistent JSONL transport intact, exposes sanitized guidance and completes failure handling without crashing the desktop or persistent agent
