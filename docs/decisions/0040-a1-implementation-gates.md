# 0040: A1 implementation proceeds on the owner's decision; the recorded gates it does not close

Date: 2026-10-20

Status: Decided by the application owner for implementation. Distribution remains gated by [0036](0036-manimgx-wheel-licensing-position.md), which stays open.

Decision owner: Firas, as application owner and distributor. This record states what he decided and what he explicitly did not decide; it does not resolve 0036 on his behalf.

Affected requirements: ENG-01 to ENG-11, FR-050, FR-051, FR-052, PRD sections 8.1, 13.1, 14.2, 17.1 to 17.4, NFR-02, NFR-04. Implements ladder change **A1** of `OPENSPEC_MANIMGX.md` section 8. Related: [0031](0031-manim-0-22-and-python-3-13-floor.md) (the ManimCE 0.22.0 and Python 3.13 floor the fallback keeps), [0036](0036-manimgx-wheel-licensing-position.md), [0038](0038-gate-5-client-device-assumption.md), [0039](0039-retire-the-template-systems.md) (C1, which unblocked this change).

## Context

A1's specification was archived complete, with its delta specs synced into `openspec/specs/managed-engine-runtime/` and `openspec/specs/engine-dependency-readiness/` and its text absorbed into the PRD as ENG-01 to ENG-11. Three gates stood between that specification and its implementation: 0036's licensing question, C1's removal of the template engine-version pins, and the unresolved Python 3.13 versus 3.14 choice.

C1 is implemented and archived as of commit `cf6e643`. `MANIM_VERSION` is reachable from `python_runtime.rs` and one `project_manager.rs` site, which is what C1 existed to achieve.

The other two were not closed by any artifact, so this record states how implementation proceeds across them.

## Decisions

### 1. Implementation proceeds; 0036 stays open as a distribution question

The owner decided to implement A1 now, while 0036 remains unanswered. The separation he drew is between **writing the provisioning code** and **distributing a build that runs it**:

- Implementation, automated verification and local developer-machine provisioning proceed.
- 0036 continues to govern distribution. No build that provisions ManimGX is released to the client, by the tagged channel of Decision 0028, the local installer route of `OPENSPEC_MANIMGX.md` §2.8 or a macOS target of §4, until 0036 is answered.

This supersedes, for implementation only, the "A1 implementation does not start" consequence in 0036 and the matching statement in PRD section 17.4. Neither the licensing question nor its obligations are decided here, and nothing in this record may be read as choosing one of 0036's four options. If the owner later chooses Option C or D, the per-engine layout and selection logic built here survive the change of default; only the default engine flips.

### 2. The managed Python baseline stays 3.13

ManimGX 0.1.1 requires `>=3.13` and recommends 3.14. The owner made no choice to move, so `PYTHON_VERSION` stays `3.13`, unchanged from Decision 0031. A Python below 3.13 is rejected on both engine paths. Raising the pin to 3.14 requires the owner's explicit decision together with updated runtime pins, setup text, fixtures and acceptance evidence; this implementation authorizes no implicit upgrade, and no setup string claims 3.14.

### 3. What A1's evidence does and does not prove

A1 proves runtime provisioning. It does not prove the migrated production render path, and the ledger entry for it must not be read as though it did.

- **A0 gate 5 stays assumed, not measured** ([0038](0038-gate-5-client-device-assumption.md)). Nobody has rendered ManimGX inside the client's Windows guest on a Mac. The install-time device probe of ENG-03 and the provisioned ManimCE fallback of ENG-04 are what carry that risk, which is why both are load-bearing here rather than defensive extras and why neither may be weakened on the grounds that the gate is "assumed passed".
- **Windows ARM64 is unsupported.** ManimGX 0.1.1 publishes a `win_amd64` wheel and no `win_arm64` wheel. Setup identifies an ARM64 interpreter before attempting an unavailable wheel, and the application neither claims ARM64 support, builds from source, nor assumes emulation works.
- **Production render, export and cache compatibility are A2's release gates.** A1 changes no render argv, no preview cache identity and no static validation gate, and it does not prove that an existing ManimCE project renders or exports under a ManimGX selection. A2 must establish that before release.
- **Composition policy while the fallback is active is A3's and J1's.** A1 conveys the active engine identity and the fallback reason; it rewrites no charter and claims no dual-engine generation.
- **The engine-selection setting is J2** and is deliberately absent. The active engine is decided by the install-time probe.

### 4. One pre-existing defect bounds A1's own verification

Driving a render through the persistent agent over JSONL never reaches a terminal event: Manim writes the MP4 and logs success while the agent emits `progress` indefinitely, observed past 20 minutes on a one-second scene, reproducing on commit `6b4d8e6` before C1. `renderer/tests/test_persistent_agent_e2e.py` only exercises that path under `EVS_RUN_MANIM_E2E=1`. The defect predates this change and needs its own.

A1 is therefore verified through provisioning, the dependency report, the isolated probe child and the direct render controller, and **not** through an end-to-end render over the agent loop. The ledger entry says so rather than claiming an end-to-end render.

## Consequences

- `docs/implementation-ledger.md` records A1 as implemented with the verification boundary of decision 4 stated explicitly, and keeps 0036 as an open distribution blocker rather than a closed one.
- PRD section 17.4's statement that 0036 blocks A1 implementation is narrowed by this record to distribution; section 17.4 is amended to cite it.
- A machine with no usable Direct3D 12 device gets a provisioned, verified ManimCE 0.22.0 and a retained reason, not a silent failure at first render.
