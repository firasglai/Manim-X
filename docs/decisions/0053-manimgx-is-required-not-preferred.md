# 0053: ManimGX is required; the Manim CE fallback is offered, never substituted

Date: 2026-11-20

Status: implemented; checks pass. Amends the automatic-fallback behaviour of ENG-04.

Requirements: ENG-04 (what the installer provisions when the device probe fails), ENG-07 (engine selection), FR-128 and Decision 0037 (the `ty` static stage, which only ManimGX carries). Relates to Decision 0036, which remains open and blocks distribution. Relates to Decision 0038, the unmeasured client device assumption.

## Decision

A failed ManimGX device probe is now a **failed setup**, not a silent migration to a different engine. The installer reports that the graphics device cannot run ManimGX, names the probe's reason, and stops.

Manim CE is still provisioned, verified and activated exactly as before — but only when it is asked for by name, through a separate `install_fallback_engine` command surfaced as an explicit "Install Manim CE instead" action on the device-failure block. The fallback code path, its smoke test and its activation record are unchanged.

`RuntimeInstaller::start` and `install` take an `allow_fallback` flag. `install_python_runtime` and `repair_python_runtime` pass false; only the new command passes true.

## Reason

The product is built around ManimGX, not merely defaulted to it. The composer writes against the ManimGX API, the `engine-api` resource snapshot is ManimGX's, the static validation gate of FR-128 uses ManimGX's `ty` checker, and the rendering path has only ever been exercised on ManimGX.

Manim CE is a different engine with a different API. Substituting it automatically produces an application that installs cleanly, reports itself ready, and then fails on the first composed scene — because scenes written for ManimGX do not run on ManimCE unchanged. Decision 0037 already records that the ManimCE path cannot detect unknown constructor keywords statically and reports that stage as degraded. An engine that degrades the gate and cannot run the composer's output is not an equivalent substitute, and presenting it as one moves a discoverable install-time failure to an undiagnosable run-time one.

Keeping the fallback reachable, rather than deleting it, preserves the value the device probe was built for: on Windows there is no CPU renderer for ManimGX, so a machine with no usable device has no ManimGX path at all. Someone in that position should be told why, and then allowed to choose a working-but-different engine knowingly. That is a different thing from being moved onto it quietly.

## Consequences

- A machine that fails the device probe now reaches a stop, with a stated reason and two ways forward: fix the device, or accept Manim CE knowingly.
- Decision 0036's Option C ("make ManimCE the default and ManimGX opt-in") becomes harder to adopt later, because this decision moves in the opposite direction. If 0036 is answered with Option C or D, this record is superseded.
- **This sharpens Decision 0036 rather than resolving it.** ManimGX was already the normal case; it is now the only case the installer will reach on its own. The open question of distributing a product whose required engine carries a GPL-3.0-or-later wheel is unchanged in substance and more plainly unavoidable in form.

## Verification boundary

74 Rust runtime tests pass unchanged. Three frontend tests cover the new behaviour: a failed probe states that ManimGX is required and setup stopped; the Manim CE action appears only after a device failure and fires the explicit command; and it is absent when the probe passed.

Not verified: no device failure has been reproduced on real hardware, so the stop path and the explicit fallback install have been exercised only through the component tests and not on a machine that actually lacks a usable device. Decision 0038's unmeasured-client-device assumption still stands.
