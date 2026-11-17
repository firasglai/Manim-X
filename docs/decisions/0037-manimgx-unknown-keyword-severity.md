# 0037: An unsupported ManimGX constructor keyword is a warning, not a blocker

Date: 2026-10-20

Status: **Decided.** The measured severity wins over the ladder's A2 done-when text. A2 (`add-manimgx-render-backend`) is specified and archived; **nothing here is implemented**, so this record fixes what A2's acceptance may claim rather than describing behaviour that runs.

Affected requirements: RE-12 (severity requires engine-specific evidence), FR-127 (`passed_with_warnings`, and findings provenance), FR-128 (ManimGX's shipped static types replace the generated keyword surface). Related: Decision 0034, which established that severity is a property of each rule and is fixed by measurement against real render outcomes; `OPENSPEC_MANIMGX.md` §2.11 (the measurement) and §8 change A2 (the conflicting done-when text).

## Context

Two statements about the same defect disagree.

**The specification.** `static-scene-validation` requires that, except for the RE-07 safety policy, a ManimGX finding is `blocking` only where the defect it represents was measured to fail a real ManimGX render, and `warning` where it was measured to render successfully with wrong output. An unsupported constructor keyword is therefore a warning that permits the render, and a result whose only finding is that keyword is `passed_with_warnings`.

**The ladder.** `OPENSPEC_MANIMGX.md` §8, change A2, lists among its done-when conditions that "`ty` blocks a misspelled keyword before the render queue is reached."

Those cannot both be acceptance criteria. The first permits the render; the second requires it to be stopped.

## The measurement that decides it

`OPENSPEC_MANIMGX.md` §2.11 measured the three defect classes with `ty 0.0.89` and then with `manimgx render`. The keyword row is the one that matters:

| Defect | `ty` | `manimgx render` |
| --- | --- | --- |
| `m.Circle(colour=m.BLUE)` | caught, exit 1, `unknown-argument`, prints the real signature | **exit 0**, clean layout report, wrong video |

The defect scene renders. It exits 0, reports no layout problems, and its storyboard contains **no ManimGX `BLUE` (88, 196, 221) pixels at all**, where the correct control scene has 1256 of them. ManimGX documents the behaviour behind this: most mobjects and animations silently ignore keywords they do not accept.

So the keyword defect is, by measurement, the exact case Decision 0034 calls a warning: a defect that renders successfully with wrong output. The other two measured classes — an unknown attribute or method, and a misspelled class name — fail the render with an `AttributeError` at exit 1, and are blocking by the same rule.

## Decision

**The measured rule wins. An unsupported ManimGX constructor keyword is a `warning`, it does not prevent a render, and A2's keyword-blocking done-when text is withdrawn as an acceptance criterion.**

The ladder's phrasing confuses the checker's exit status with a render outcome. `ty` exits 1 on this defect — that is a diagnostic exit, not evidence that the render fails, and RE-12 now says so explicitly. Keeping the blocking criterion would mean choosing a severity because of a tool's exit code, which is precisely what Decision 0034 forbids.

The decision is also narrow. It does not weaken detection: the finding is produced, carries its source location and symbol, retains the real signature where the declarations supply it, and travels to the composer as advisory evidence. A renderer exiting 0 does not erase it. What the decision rejects is the claim that rendering must stop.

## What A2 acceptance verifies instead

- `ty`, at its pin, **detects** the unsupported keyword against ManimGX's shipped declarations, and the finding records its rule identity, source location and symbol.
- The finding **propagates** as a warning: the result is `passed_with_warnings`, the composed proposal is not rejected for it, and a requested render proceeds despite the checker's diagnostic exit 1.
- The two measured blocking classes — unknown member and misspelled class — do prevent render-child execution and proposal enqueue, with their measured rule, location and compatible RE-09 category.
- No acceptance step claims that keyword blocking was delivered.

## Consequences

- `docs/prd.md` RE-12, FR-127 and FR-128 carry the severity rule, the `passed_with_warnings` outcome and the explicit statement that checker exit status is not render evidence.
- `OPENSPEC_MANIMGX.md` §8's A2 done-when text is superseded on this point. That file is migration scaffolding and §1 says it is deleted once the last change archives, which is why the resolution is recorded here rather than left as an edit to it.
- A warning that permits a wrong-coloured video to render is a deliberate trade. The alternative — blocking on a rule whose measured outcome is a successful render — would make the gate's severities unfalsifiable, and the hazard this finding exists to surface is a hallucinated keyword in composed code, which the composer sees as advisory evidence either way.
- A rule migrated from the ManimCE gate without a measured ManimGX outcome is not enabled with a guessed severity; its acceptance stays incomplete until its ManimGX fixture and known-good control are measured.
