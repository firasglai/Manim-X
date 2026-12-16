# Shared runtime contract fixtures

Cross-process fixtures for the four A1 runtime contracts. Every consumer — the Rust host, the
Python agent and the TypeScript frontend — checks itself against these same files, so a drift in
one process fails a test rather than reaching the user as a mislabelled runtime.

Naming is load-bearing: a file is validated against the schema its name begins with, and
`-valid-` files must pass while `-invalid-` files must be **rejected**. A negative fixture that
starts passing is a schema that stopped constraining something.

| Prefix | Schema |
|---|---|
| `selection-` | `schemas/runtime-selection.schema.json` — the native `runtime/active-engine.json` record |
| `status-` | `schemas/runtime-status.schema.json` — the frontend DTO from `getPythonRuntimeStatus` |
| `setup-event-` | `schemas/runtime-setup-event.schema.json` — one `runtime://setup-event` payload |
| `dependency-report-` | `schemas/dependency-report.schema.json` — the agent's `checkDependencies` result |

## What the fields mean

**Engine identity.** `engineId` is one of exactly two supported identifiers, `manimgx` or
`manim-ce`, and it is paired with its one supported version: `0.1.1` or `0.22.0`. The pairing is
enforced, so `selection-invalid-version-pair.json` (ManimGX at CE's version) is rejected. A
status payload separates `activeEngineId` — what was verified and activated — from
`attemptedEngineId`, what setup was last working towards, so a failed ManimGX attempt stays
visible beside an active ManimCE fallback.

**The device probe is the gate, and `notRun` is not success.** `deviceProbe.outcome` is
`passed`, `failed`, `notRun` (status only: no probe has happened yet) or `notApplicable` (the
ManimCE path, which has no device requirement). A ManimGX selection is only valid with a probe
that actually passed — `selection-invalid-gx-without-passed-probe.json` is rejected — and a
ready ManimGX status implies the same. `notApplicable` on the CE path is never a passed ManimGX
probe.

**A fallback carries its reason.** `selectionSource` is `deviceProbe` (ManimGX, probe passed),
`deviceProbeFallback` (ManimCE after a ManimGX probe failure) or `legacy` (a previously verified
managed ManimCE environment, retained without migration). A `deviceProbeFallback` record must
carry a non-empty `fallbackReason`, which is what survives a restart and a dismissal of the setup
gate so the ordinary dependency view can still explain why ManimCE is active.
`selection-invalid-fallback-without-reason.json` is rejected.

**Verification identity.** `fingerprint` binds the verification to the interpreter version,
platform, architecture and a digest over the verified distribution name/version pairs. A changed
fingerprint means setup or probe renewal, not a cheap re-blessing of a replaced environment.

**Readiness is verification, not download.** A `ready: true` status must name an activated
engine (`status-invalid-ready-without-engine.json` is rejected), and a `readyForRendering: true`
dependency report must have `hostAgreement: "agreed"`
(`dependency-report-invalid-ready-with-mismatch.json` is rejected). `hostAgreement` is `agreed`,
`mismatch` or `unknown`, the last covering a missing or unsupported bootstrap selection — which
is reported as unready rather than guessed.

**Inapplicable is not missing.** A dependency row carries `applicable`, and an inapplicable row
cannot be required or report a version. LaTeX on the ManimGX path is
`applicable: false` — it is not probed and not shown as missing. On the ManimCE path it is
`applicable: true, requiredForRendering: false` with guidance that says ManimCE scenes needing it
cannot render without it. `dependency-report-invalid-required-inapplicable.json` is rejected.

**No paths reach the frontend.** The host owns runtime, interpreter, FFmpeg and log locations.
`pythonPath`, `ffmpegPath`, `managedRoot`, `logPath`, a per-component `path` and a dependency
`executablePath` are all rejected rather than renamed — see
`status-invalid-interpreter-path.json`, `selection-invalid-interpreter-path.json` and
`dependency-report-invalid-executable-path.json`. A provisioning log is reported as the boolean
`hasLog` and opened through a parameterless native action.

**Component identifiers are bounded and shared.** `python`, `engine`, `support`, `checker`,
`ffmpeg`, `latex`, `agentCli`. `engine` is whichever engine the host selected, which is why the
old flat `manim` row is rejected by `status-invalid-unknown-component.json`.

**Setup stages stay distinguishable.** `probingDevice` and `provisioningFallback` are separate
stages, and `failed`, `cancelled` and `completed` are three different terminal outcomes. A
failure names its cause and is never reported at 100% —
`setup-event-invalid-failed-at-completion.json` and
`setup-event-invalid-failed-without-error.json` are both rejected. `percentage` describes progress
through setup stages and never a measured GPU-job percentage.
