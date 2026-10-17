# 0034: A pre-render static validation gate, generated per pinned Manim version

Date: 2026-10-17

Status: **Specified, not yet implemented.** The measurements below come from a throwaway prototype, not from committed code. No renderer, Rust or frontend code changes with this record; what lands is `schemas/scene-code-findings.schema.json`, the PRD amendment (RE-12, FR-127, FR-128, RE-07) and this record.

Affected requirements: **RE-12 (new)**, **FR-127 (new)**, **FR-128 (new)**, RE-07 (amended — the existing AST checks become the first stage of a larger gate), FR-086 (application-owned validation, unchanged in substance), RE-09 (structured errors), RE-11 (render caching — the gate runs before the cache is consulted). Related: Decision 0032, which removed the model-based critic and named a deterministic replacement as future work; Decision 0031, which set the ManimCE 0.22.0 / Python 3.13 floor this gate is generated against.

## Context

`renderer/renderer_agent/scene_analysis.py` is 44 lines. It parses for syntax errors and finds classes deriving from `Scene` / `ThreeDScene` / `MovingCameraScene`. RE-07 adds a list of banned constructs. Nothing checks whether the Manim API is used *correctly*, so every API mistake costs a full render to discover — and a render is the most expensive step we have.

`ENHANCEMENTS.md` Step 1a proposed five static checks and suggested matching calls against installed ManimCE signatures via `inspect`, so the checker would follow the pin automatically. Two prototypes were built to test whether that is the right shape. Both ran against ManimCE 0.22.0 on Python 3.13.15.

### Prototype 1 — what an off-the-shelf type checker gives us

ManimCE 0.22.0 ships `py.typed`, so pyright and mypy can resolve the API surface directly. Ten fixtures, one per failure class named in Step 1a, plus a known-good control. Every fixture was then **actually rendered** to establish which failures are real.

Ground truth first. Six fixtures fail a render; four render `exit=0` and produce wrong output:

| Fixture | Render | Real failure |
| --- | --- | --- |
| unknown names | exit 1 | `NameError` |
| bad keyword | exit 1 | `TypeError: Mobject.__init__() got an unexpected keyword argument 'fill_colour'` |
| missing argument | exit 1 | `axes.plot()` missing `function` |
| import policy | exit 1 | `ModuleNotFoundError: manim_physics` |
| `self.play(circle)` | exit 1 | `TypeError: Object Circle cannot be converted to an animation` |
| MathTex escape | exit 1 | `ValueError: latex error converting to dvi` |
| no `construct` | exit 0 | empty video |
| time never advances | exit 0 | static video |
| animates a never-added mobject | exit 0 | silently nothing |
| updater keyed to frame count | exit 0 | wrong motion |

Against that, the checkers scored:

| Failure class | pyright 1.1.414 | mypy 2.4.0 | ruff 0.17.1 |
| --- | --- | --- | --- |
| unknown names | 3 of 3 | 3 of 3 | F405 noise on every symbol |
| bad keyword | miss | miss | miss |
| missing argument | caught | caught | miss |
| import policy | caught | caught | partial (F401 only) |
| `self.play(circle)` | miss | miss | miss |
| MathTex escape | 1 of 2 strings | miss | 1 of 2 (W605) |
| all four exit-0 classes | miss | miss | miss |
| **known-good control** | **0 false positives** | **0 false positives** | F403/F405 flood |

Three findings decided the design.

**A type checker cannot see a bad keyword, because every Manim constructor takes `**kwargs`.**

```
Circle    **kwargs=True  required=[]
Text      **kwargs=True  required=['text']
MathTex   **kwargs=True  required=[]
Transform **kwargs=True  required=['mobject']
```

`fill_colour`, `thickness`, `fontsize` all type-check clean and all kill the render. This also rules out the `inspect`-based approach Step 1a proposed: reading one signature tells you nothing, because the keyword is accepted by that signature and rejected further down the MRO.

**The published stub is looser than the runtime.** `Scene.play` is typed `(*args: Animation | Mobject | _AnimationBuilder, ...)`, so `Mobject` is inside the accepted union and `self.play(circle)` is legal to both checkers — while the runtime raises `TypeError: Object Circle cannot be converted to an animation`. No type checker can catch this class; ours can, trivially.

**The dangerous half of MathTex escaping is invisible to every tool.** For `MathTex("\frac{1}{2} \times \alpha")`, Python sees:

```
'\x0crac{1}{2} \times \x07lpha'
```

`\f`, `\t` and `\a` are *valid* Python escapes, so nothing warns; the LaTeX is silently corrupted and fails at dvi conversion. Only `\s` in `\sum` tripped an invalid-escape warning.

pyright and mypy are equivalent on these fixtures once flags are matched — mypy's apparent miss on the import policy was a `--ignore-missing-imports` choice, and without it mypy reports `import-not-found` too. They differ only on the invalid-escape warning, which ruff's `W605` also covers and which our own rule covers better.

### Prototype 2 — the generated keyword surface

Because no existing tool can check keywords, the question is whether we can generate a trustworthy accepted-keyword set per class. The generator walks each class's MRO, unions every named parameter of every `__init__`, and then **probes the class with a bogus keyword** to confirm it actually rejects unknowns.

The probe turned out to be load-bearing. A first version also tried to detect a decorator-masked `__init__` statically and declared all 29 target classes unverifiable — `object.__init__` is `(*args, **kwargs)` and sits in every MRO. A bare `(*args, **kwargs)` pass-through forwards to a base *in the same MRO*, so the union stays correct; only constructing the object tells you whether the chain rejects unknowns.

Measured on the repository's own scene vocabulary — the 20 distinct classes constructed across `templates/default-pack/*`, `templates/reference-pack/*` and `examples/basic-circle`, plus 9 near neighbours:

- **The target case is caught in full.** All three keyword typos in the bad-keyword fixture, each with a nearest-spelling suggestion from `difflib`: `fill_colour` → `fill_color`, `fontsize` → `font_size`, and `thickness` with no suggestion because none is close enough.
- **Zero false positives, on three corpora.** The known-good control, the nine other bad fixtures (no cross-talk between rules), and — the result that matters — **all five real scene sources in the repository: 160 constructor calls, 118 keyword arguments, no findings.**
- **346 of 346 injected mutations caught (100%)**, across four families modelling what a model actually produces: British spelling, dropped underscore, spurious suffix, plural slip. This is 100% *by construction* — any keyword outside the accepted set is caught — so it confirms the mechanism rather than measuring difficulty.
- **Coverage is the honest limiting number, and it is total on our corpus**: 160 of 160 constructor call sites and 118 of 118 keyword arguments fall on a checkable class. Scenes use a small vocabulary, so a surface of a few dozen classes covers them completely.
- **It scales to the whole namespace.** 218 public `Mobject` / `Animation` subclasses exist in 0.22.0. The MRO harvest over all of them takes **44 ms**. Auto-probing the 100 that need no positional argument took 6.7 s and found **91 checkable, 9 undecidable, and zero permissive**.

**No Manim class silently swallows an unknown keyword.** The `**kwargs` chain always terminates at something that raises. That single fact is what makes the whole approach safe: an unrecognised keyword is a real error, not a guess. The 9 undecidable classes (`FadeIn`, `Union`, `ConvexHull`, `ArrowTip` and five others) fail the probe because they need real arguments, not because they are permissive — a small sample-value table fixes them, as it already did for `ReplacementTransform`, which skipped itself honestly until it was given two positional arguments.

One case the keyword surface does *not* cover: `self.play(..., duration=2.0)` is not a constructor call, and it is not fatal — `Scene.play` takes `**kwargs: Any` and **accepts it silently**, so the author's intended `run_time=2.0` becomes the default 1.0. `duration` is a real parameter of `Scene.wait`, which explains the slip. It needs its own rule against a `play` / `wait` / `add_updater` keyword surface, and it belongs in the warning channel.

## Decision

- **A pre-render static validation gate becomes a named render-engine requirement (RE-12).** It runs in the persistent agent on the AST, before a render is queued and before the render cache is consulted. Nothing from the scene under test is imported or executed, so the architecture boundary in `CLAUDE.md` is untouched: scene code still executes only in the isolated Manim subprocess.

- **The severity model is two-valued and evidence-backed, not configurable.** `blocking` is reserved for rules measured to fail a real render; `warning` is for rules measured to render `exit=0` with wrong output. The four exit-0 classes are therefore warnings that travel to the composer and never reject working code. `ENHANCEMENTS.md` proposed "a render only starts once this passes"; the render measurements show that would reject scenes that render fine, so it is not adopted. RE-07's "warnings or blockers according to a configurable rule set" is narrowed accordingly — severity is a property of the rule, fixed by measurement.

- **A type checker carries the checks it is actually good at, and nothing more.** Unknown names and missing arguments go to mypy, chosen over pyright because it is a pure-Python dependency that installs into the existing virtual environment with no Node runtime, and because the two are equivalent on the measured fixtures. `ruff` is **not** adopted for name checking: `from manim import *` turns `F405` into noise on every symbol, 8 findings on one 10-line file.

- **The keyword surface is generated per pinned version, never hard-coded (FR-128).** The generator walks the MRO, unions the named parameters, and admits a class only if a bogus-keyword probe proves it rejects unknowns. A class that fails or cannot decide the probe is **excluded and reported as unchecked**, never guessed at. The surface is content-hashed and carries the Manim version; a result generated against one surface is not comparable to a result from another.

- **The gate reports its own coverage.** `coverage` in the result document records how many constructor calls and keyword arguments were actually checked and names the classes it could not see. A clean result must never be readable as "fully checked" when the surface did not cover the scene.

- **Findings name the scene's own identifiers.** Each finding carries the author's variable name where one is recoverable from the AST, so a repair instruction can say which object it means. This is the same principle Step 1b sets for the layout checker, applied one stage earlier.

- **Repeats are folded.** Identical defects at several sites report once, with the remaining sites in `repeatedAt`, so a repair prompt is not flooded and the model does not fix only the first.

- **`schemas/scene-code-findings.schema.json` is the cross-process contract**, with a closed 12-value `ruleId` enum. Rule identities are fixed in the schema rather than invented per call site, so a rule's provenance stays auditable across a surface or type-checker upgrade. The result travels over JSONL like every other agent document.

- **The failure-pattern library stays unbuilt in this record.** Step 1a is explicit that it must be mined from our own logs rather than invented, and no mining has been done. The four rule identities drawn from the prototype's fixtures (`CODE_TEX_ESCAPE_CORRUPT`, `CODE_PLAY_ARGUMENT_NOT_ANIMATION`, `SCENE_MOBJECT_NEVER_ADDED`, `CODE_KEYWORD_IGNORED`) are in the enum because a render was observed to fail or misbehave on each. Any further pattern needs evidence from retained render logs and `evals/` first, and the enum is where it would be added.

## Consequences

- An API mistake that today costs a full render is reported in milliseconds, with a line number, the offending keyword and a nearest spelling. On the measured corpus this is free of false positives, which is the condition for the gate staying switched on.
- One new dev-time dependency: `mypy`, for the type-checker stage. The keyword stage needs nothing beyond the standard library. The prototype used `pyright` and `ruff` as comparators; neither is adopted.
- The gate is generated, so a ManimCE upgrade regenerates it in 44 ms plus a one-off probe pass rather than invalidating a hard-coded API list. This is the property Step 1a wanted, obtained by probe rather than by `inspect` alone.
- The gate is **not** a security boundary and does not become one. RE-07's banned-construct list and its "not a complete security sandbox" statement are unchanged; the import-policy rule enforces FR-086's flat allowlist mechanically, which is a correctness check that happens to overlap a safety one.
- Nine classes in the full namespace, and any class needing positional arguments the probe table does not supply, are reported unchecked rather than silently trusted. Coverage on the current corpus is total, but a scene using an exotic class will say so.
- Warnings create a new input to the composer that no approval gate covers today. A warning is advisory and freezes nothing; if a future increment lets a warning seed a repair, that needs its own record.
- Decision 0032 said nothing replaces the removed critic in that increment and named Step 1b as the intended replacement. This record covers Step 1a only. The layout checker still needs its own increment and record, and still runs inside the Manim subprocess where the live scene graph is.
