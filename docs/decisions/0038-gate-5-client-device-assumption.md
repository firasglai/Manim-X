# 0038: A0 gate 5 is assumed, not measured — the install probe and the ManimCE fallback carry the risk

Date: 2026-10-20

Status: **Decided and in force.** A0 gate 5 was deliberately skipped and A1 proceeds on an assumption. The assumption is recorded here because `OPENSPEC_MANIMGX.md` §2.14 is its only other home, and §1 of that file says it is migration scaffolding to be deleted once the last change archives.

Affected requirements: ENG-03 (the install-time device probe), ENG-04 (the provisioned ManimCE fallback), ENG-09 (the stepper reporting probe and fallback states truthfully), section 17.3 (the supported Windows environment). Related: `OPENSPEC_MANIMGX.md` §2.3 (no Windows CPU renderer), §2.13 to §2.14, §4 (the client platform), §10 (the risk register), §11 question 1 (which Mac).

## What was assumed

A0 gate 5 reads: *one frame renders on the client's machine, inside his VM.* It was **not run.** A1 proceeds on the assumption that ManimGX renders inside the client's Windows guest on his Mac.

Everything measured in `OPENSPEC_MANIMGX.md` §2 was measured on a native Windows 11 development machine with a discrete NVIDIA RTX 3050. Five of six A0 gates passed there. None of those passes says anything about a virtualized guest.

The client's configuration is the worst case for this engine, for three independent reasons:

- **No `win_arm64` wheel** (§2.1). On an Apple Silicon Mac the Windows guest is ARM64, so loading `win_amd64` requires an x64 Python under Windows Prism emulation.
- **No Windows CPU fallback** (§2.3). ManimGX's software renderer ships only in the Linux wheels, as Mesa's lavapipe. On Windows the path is wgpu to Direct3D 12 to hypervisor to Metal, with nothing to degrade to if any link is missing.
- **Hypervisor Direct3D 12 support varies.** Parallels 19/20 advertises DirectX 12, VMware Fusion is DirectX 11 era, UTM/QEMU has nothing usable.

`OPENSPEC_MANIMGX.md` §11 question 1 — whether the client's Mac is Apple Silicon or Intel — is still unanswered, so even the first of those three is undetermined.

## Why the assumption was judged cheap

Not because the risk is small. Because measuring the gate first would change *when* a failure is discovered, not *what is done about it*.

If the guest turns out to have no usable Direct3D 12 device, the remedy was always going to be the macOS build of `OPENSPEC_MANIMGX.md` §4 — which is the agreed direction regardless, since it removes the GPU and wheel-architecture risk class entirely. Running gate 5 first would have delayed A1 behind access to the client's machine in order to learn something that does not change the plan.

The gate stays available to run the moment his machine is reachable, and it remains the cheapest way to find out.

## Decision

**A1 proceeds without gate 5, and the install-time GPU probe and the provisioned ManimCE fallback are load-bearing rather than belt-and-braces.**

This is the substance of the decision, not a caveat attached to it. In a world where gate 5 had passed on the client's machine, ENG-03's probe and ENG-04's fallback would be defensive engineering against an unlikely case, and a reviewer could reasonably argue for simplifying either one. In the actual world they are the **only** things standing between an unmeasured assumption and a user whose first render fails with a GPU error on a machine the product claims to support.

Three consequences follow, and none of them may be traded away on the grounds that gate 5 is "assumed to pass":

- **ENG-03's probe is mandatory and happens at install.** A bounded, isolated one-frame render of application-owned probe content, with the resulting frame verified. An import, a version response, or the assumption recorded here, never substitutes for it. A machine with no usable device fails **at install, with an actionable device message**, never silently at the user's first render.
- **ENG-04's fallback is provisioned, not merely mentioned.** On probe failure the application installs and verifies the `manim-ce` environment and records ManimCE 0.22.0 as active only after that verification, retaining the ManimGX failure reason. A fallback that is specified but never provisioned leaves the assumption uncovered.
- **ENG-09 must not launder the assumption.** The stepper reports a failed probe as a failed probe. It never portrays the device probe as passed because a fallback succeeded, and the probe's reason survives into the ordinary dependency view after setup closes.

## Consequences

- `OPENSPEC_MANIMGX.md` §8's A0 gate table records gate 5 as not run and assumed, and the §10 risk row "client's VM exposes no usable Direct3D 12 device" stays **open**, with its likelihood unknown and its impact high.
- `docs/prd.md` section 17.3 states the supported Windows environment as a compatible x64 interpreter on a machine with a usable Direct3D 12 device, **established by the probe rather than assumed**, and names the provisioned ManimCE fallback as the supported configuration where that device is absent.
- The A0 ledger entry's gate-5 checkbox stays unchecked. Its older wording that gate 5 "stays the blocker for A1" is superseded by this record: gate 5 no longer blocks A1, it is assumed, and A1's remaining block is the licensing question of Decision 0036.
- `OPENSPEC_MANIMGX.md` §11 questions 1 and 2 — which Mac, and whether to add a macOS target — stay open. Answering question 1 is a precondition for running gate 5 meaningfully.
- Running gate 5 later and finding it fails does not invalidate A1's specification. It promotes the macOS build from a likely direction to a requirement, and it makes the fallback the client's actual engine.
