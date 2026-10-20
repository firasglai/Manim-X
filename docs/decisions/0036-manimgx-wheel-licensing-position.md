# 0036: The licensing position of the provisioned ManimGX wheel

Date: 2026-10-20

Status: **Open — awaiting the application owner's decision.** This record states the question, the facts, the options and the consequences of each. **It decides nothing.** Until it is answered, A1 (`add-manimgx-runtime-environment`) implementation and any distribution of the application that provisions ManimGX are blocked.

Decision owner: Firas, as application owner and distributor, with licensing review as needed. No agent, specification or ledger entry may resolve this on the owner's behalf.

Affected requirements: sections 17.3 and 17.4 (supported environment and packaging), ENG-02 (the pinned ManimGX package set), ENG-01 and ENG-04 (what the installer provisions). Related: Decision 0028, which set the tagged release channel and private-repository client distribution; Decision 0031, which set the ManimCE 0.22.0 and Python 3.13 floor that remains the fallback's package set.

## Context

ManimGX's own source is MIT. Its published native wheels are not only its own source: they bundle x264, and the wheel as a whole is therefore **GPL-3.0-or-later**. This is recorded in `OPENSPEC_MANIMGX.md` §3.6, carried in the §10 risk register as a certainty rather than a possibility, and left open as §11 question 3.

Before this migration the question does not arise in this form. The application provisions ManimCE and FFmpeg, and the client runs a locally installed desktop build. After A1, the installer provisions the ManimGX wheel on **every** machine as the default engine, as part of first-run setup that the application performs on the user's behalf. The ManimCE fallback of ENG-04 is provisioned only when the device probe fails, so the ManimGX wheel is the normal case, not the exception.

That makes the licence a property of the shipped product rather than a footnote about a development dependency. Two facts narrow the question:

- The application does not link ManimGX. It invokes the `manimgx` CLI as an isolated subprocess (RE-01, RE-02), and the two processes exchange no code.
- The application does not redistribute the wheel's bytes today. First-run setup fetches it from the package index at install time, on the user's machine.

Neither fact disposes of the question. The product's own setup flow is what places a GPL-3.0-or-later artifact on every user's machine as a required component of a product the owner distributes, and whether that arrangement is acceptable — and under what obligations — is a judgement about the distribution position, not about the architecture.

`OPENSPEC_MANIMGX.md` §4 adds a second reason this matters now rather than later: a macOS build is the likely remedy for the client's virtualized Windows guest, and a macOS build is a second distribution channel for the same wheel.

## The question

Is placing a GPL-3.0-or-later ManimGX wheel on every user's machine, through the application's own installer, an acceptable licensing position for this distributed application — and if so, under what obligations?

## Options

**Option A — accept the position as it stands.** The installer provisions the GPL-3.0-or-later wheel, and the owner accepts whatever obligations follow from distributing a product whose required engine carries that licence.

Consequences: A1 proceeds unchanged. The default path keeps every measured benefit of ManimGX — no LaTeX prerequisite, Typst typesetting, the `ty` static stage, GPU rendering, 0.44× realtime at 1080p60. The obligations themselves need to be determined and then met; they are not determined by this record, and "accept" does not mean "ignore". Any future closed-source or commercial posture for the application inherits the position.

**Option B — accept it, but keep the provisioning route user-mediated.** The installer fetches the wheel from the public index on the user's machine and never carries its bytes in the application's own artifacts, and that boundary becomes a recorded constraint rather than an implementation accident.

Consequences: A1 proceeds, with ENG-01 and ENG-02 gaining an explicit prohibition on vendoring or mirroring the wheel inside the installer or the release channel. Offline installation and air-gapped setup become unsupported, which they effectively are today. This option narrows the exposure without removing it, since the product still requires the component and still installs it; whether the narrowing is legally meaningful is exactly the judgement this record defers.

**Option C — make ManimCE the default and ManimGX opt-in.** The installer provisions ManimCE as it does today, and the user chooses ManimGX explicitly.

Consequences: the migration's premise is inverted. The LaTeX prerequisite returns for the default path, which `OPENSPEC_MANIMGX.md` §3.4 calls the worst prerequisite the product has. The `ty` static stage of FR-128 and the measured keyword detection of Decision 0037 apply only to the opt-in path, so the default path keeps the unsound keyword probe the A2 specification retires. A1's per-engine layout and ENG-07's selection logic are still needed — only the default flips — so this option does not reduce the work, and J2's engine-selection setting becomes a prerequisite rather than deferred work. The migration's reason for existing largely disappears.

**Option D — do not ship ManimGX at all.** The migration stops at A0's measurements.

Consequences: the A1 to A3 and J1 ladder is abandoned. The product keeps ManimCE 0.22.0, its LaTeX prerequisite and its runtime keyword probe. The A0 spike's measurements remain useful as a record of what was available and declined. The silently-ignored-keyword hazard that `ty` was going to catch does not arise, because ManimCE raises on an unknown keyword — but neither does any of ManimGX's measured advantage.

## What this record does not do

It does not pick an option, rank them, or imply that Option A is the default because it is listed first. It does not assert what the GPL-3.0-or-later obligations are in this configuration, because that is a licensing judgement the owner must make or commission.

## Consequences until it is answered

- A1 implementation does not start. Its specification is complete and archived; its 25 tasks stay unchecked.
- No build that provisions ManimGX is distributed, including the local installer route of `OPENSPEC_MANIMGX.md` §2.8 and any macOS target of §4.
- A2, A3 and J1 inherit the block, because each is downstream of A1.
- Specification work may continue. Writing requirements creates no distribution and no obligation.
- `docs/implementation-ledger.md` carries this as an unchecked blocker on the A1 entry, and `docs/prd.md` section 17.4 states it as an unresolved condition on distribution.
