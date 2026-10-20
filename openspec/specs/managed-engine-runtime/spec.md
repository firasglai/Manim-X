# managed-engine-runtime Specification

## Purpose
Provide a reproducible local engine environment and discover device incompatibility during setup, with a verified and visible ManimCE fallback before work begins.

## Requirements

### Requirement: Managed runtimes are separated by engine

The application SHALL provision its default `manimgx` environment under a short host-owned `runtime/envs/manimgx` root and provision fallback `manim-ce` under `runtime/envs/manim-ce`. Each SHALL have its own interpreter and engine package set. Provisioning SHALL leave system Python, saved projects and any previously verified other-engine environment unchanged.

#### Scenario: First installation on a supported machine
- **WHEN** a clean supported machine starts runtime setup
- **THEN** the application provisions the ManimGX environment separately from system Python and does not provision CE unless fallback is needed

#### Scenario: One environment cannot be created
- **WHEN** setup cannot create or complete one engine environment
- **THEN** setup identifies that engine's failure, does not mark it ready, and leaves the other engine environment and saved project content unchanged

### Requirement: Managed package versions are reproducible

ManimGX setup SHALL install `manimgx==0.1.1` and the complete eighteen-distribution exact package set measured in `OPENSPEC_MANIMGX.md` §2.9, including `manimgx-fonts==2026.9.26.post1` and `manimgx-fonts-cjk==2026.9.26.post1`. It SHALL additionally install and verify `ty==0.0.89` as a separate dependency, plus the agent support libraries and an FFmpeg executable. Neither the checker nor FFmpeg appears in those eighteen distributions, and the ManimGX wheel ships no FFmpeg binary: the engine encodes its own renders natively, while export invokes an `ffmpeg` executable, so readiness SHALL still require one. CE fallback SHALL retain the supported `manim==0.22.0` package set. An unsupported engine version or incomplete required package/tool set SHALL prevent readiness.

#### Scenario: Clean ManimGX setup completes
- **WHEN** ManimGX setup verifies its installed packages and tools
- **THEN** all eighteen engine distributions match their exact pins, both font distributions are present, and the separately installed checker reports version 0.0.89

#### Scenario: Package presence hides an incomplete or mismatched runtime
- **WHEN** the engine imports but a required font distribution, support module, FFmpeg or separate checker is missing, or an engine or checker version is unsupported
- **THEN** the runtime remains unready and setup identifies the missing or unsupported component instead of accepting an import-only check

### Requirement: ManimGX device support is proven during installation

Before activating ManimGX, setup SHALL complete a bounded isolated one-frame render using application-owned probe content in the candidate environment and verify the resulting frame. An import, version response or assumed client gate SHALL NOT substitute for that test. On Windows, success SHALL require a usable Direct3D 12 device; the application SHALL NOT promise a Windows CPU renderer. Probe output SHALL stay local and outside the user's project.

#### Scenario: A usable device renders the probe
- **WHEN** the isolated setup probe completes successfully and produces a valid frame
- **THEN** setup records the successful device result and permits ManimGX activation only after the remaining runtime checks also pass

#### Scenario: Device initialization fails or produces no frame
- **WHEN** the probe crashes, reports no usable device, times out or exits without a valid frame
- **THEN** ManimGX setup visibly fails during installation with an actionable device/probe message and enters CE fallback provisioning instead of postponing discovery until a user render

### Requirement: Fallback is provisioned before activation

On ManimGX device-probe failure, the application SHALL provision and verify the `manim-ce` environment, record `manim-ce` version `0.22.0` as active only after verification, and retain the ManimGX failure reason. Fallback SHALL be visible to the user. A failed download, invalid package set or user cancellation SHALL NOT be mislabeled a successful device fallback.

#### Scenario: A machine has no usable ManimGX device
- **WHEN** the device probe fails and CE provisioning and dependency verification succeed
- **THEN** setup reports that ManimGX is unavailable and ManimCE 0.22.0 is active, with the probe reason available after restarting the application

#### Scenario: Fallback provisioning also fails
- **WHEN** the device probe fails and CE provisioning or verification fails
- **THEN** setup reports both the device failure and fallback failure, keeps readiness false, and offers retry or repair without claiming an active usable engine

### Requirement: Activation survives restart without accepting partial installs

The application SHALL record only verified engine selections and SHALL revalidate the selected environment on restart. A failed or cancelled replacement SHALL preserve the last verified selection if still usable. Repair SHALL remain confined to application-owned runtime storage and SHALL NOT delete saved scenes, previews, exports or approvals.

#### Scenario: Restart after fallback
- **WHEN** the application restarts with a valid recorded CE fallback
- **THEN** it resolves the CE environment and retains the fallback explanation instead of silently selecting ManimGX because that directory exists

#### Scenario: Installation is interrupted or the selection is corrupt
- **WHEN** setup is cancelled or interrupted, or the recorded selection is invalid or points to an incomplete environment
- **THEN** no partial runtime is reported ready, an earlier verified usable selection is retained if available, and otherwise setup stays blocked with recovery guidance

### Requirement: Installation failures have bounded and accurate diagnostics

Package downloads SHALL use the measured 180-second HTTP timeout rather than the default 30 seconds. Setup SHALL use a short runtime root with a checked Windows path budget. A path-length failure matching the measured temporary-file persistence signature SHALL be explained as a Windows path-length problem, with retry guidance and retained logs, rather than simply reported as a missing path. Unsupported Windows interpreter architecture SHALL be identified before attempting an unavailable wheel.

#### Scenario: A package response exceeds the old timeout
- **WHEN** a package response arrives after 30 seconds but within the configured 180-second HTTP timeout
- **THEN** provisioning allows that response rather than failing at the old default deadline

#### Scenario: Windows path length prevents package installation
- **WHEN** the path-budget check fails or installation reports the measured long-path temporary-file persistence error
- **THEN** setup reports the path-length cause, remains unready, retains diagnostic evidence and gives short-location recovery guidance without telling the user merely to create a missing directory

#### Scenario: Windows Python cannot load the published wheel
- **WHEN** the selected Windows interpreter is ARM64 rather than compatible x64 and no compatible interpreter has been verified
- **THEN** setup reports that ManimGX 0.1.1 supplies only a win_amd64 wheel and does not claim ARM64 support, install from source or assume that emulation works

#### Scenario: User cancels an in-progress device probe
- **WHEN** the user cancels setup while the isolated probe is running
- **THEN** its process and relevant children are terminated, logs are retained, no new engine is activated, and fallback is not started as if cancellation were a device incompatibility
