# 0044: A2 as shipped: engine-dispatched rendering, a `ty` static gate and a v2 findings contract

Date: 2026-10-23

Status: **Implemented** in commits `ec5e1b8`, `3982a4c`, `c3c2d6d` and `2149f52` on `firasglai/fix-desktop-build-failure`. Automated suites passed at the last commit (`pnpm check` with the repository `.venv` on PATH: 124 frontend tests, 398 Python tests with 1 skipped; `cargo fmt --check`, `cargo clippy -D warnings`, `cargo test` 125 passed). Not measured by this record: real GX preview/export timings through the host queue path, and the client device (Decision 0038).

Affected requirements: RE-01, RE-07, RE-09, RE-11, RE-12, FR-086, FR-127, FR-128, ENG-07, ENG-10. **RE-13 is not delivered by these commits** (see Not delivered). Related: Decisions 0034, 0036, 0037, 0038, 0041, 0042. Change: `openspec/changes/archive/2026-10-20-add-manimgx-render-backend/`.

## Context

A2 specified a render backend that dispatches on the host-selected engine and a pre-render static gate that checks scenes against ManimGX's shipped types. This record states what the code does, and where it differs from or adds to the specification, so the PRD and ledger are not read as promising more or less.

## What shipped

- **Dispatch, not translation.** `engine_selection.py` validates the host's `EVS_RENDER_ENGINE_ID` / `EVS_RENDER_ENGINE_VERSION` bootstrap against what is installed in the interpreter and resolves the engine's executables from that interpreter's own environment, never from a global PATH. `require_engine` raises; nothing retries the other engine. An unusable selection fails the render as `MISSING_DEPENDENCY` before any child starts and before a hash exists.
- **Two argv branches.** ManimGX: `manimgx render scene.py Class -r WxH --fps N -o scene.mp4 --preset medium --crf 23` (flags measured on 0.1.1). The CE branch is unchanged. ManimGX output is the one exact path requested beside the copied scene, checked for containment in the job directory and non-empty content; the recursive newest-MP4 search stays CE-only.
- **Cache identity.** `compute_render_hash` takes the engine and hashes engine id **and** version (previously only a Manim version, which would have served one engine's video for the other). The frozen encoder settings are hashed for ManimGX only. There is no `missing` placeholder: an unresolvable engine is a miss in `cached_render` and an error elsewhere. A recorded hash with empty media is not a hit, and a miss never removes the retained stale preview.
- **UTF-8.** `PYTHONUTF8=1` is forced in the render child after the passthrough copy, so a parent value cannot win.
- **Static gate.** `static_gate.py` runs the RE-07 AST checks and then the pinned checker, `ty==0.0.89`, with `--python <env>` and `--output-format concise`. Nothing is imported or constructed in the agent. `keyword_surface.py`, its tests, its on-disk cache, the mypy stage and the logger-muting machinery are deleted; `mypy` is removed from the renderer dev extra and `ty==0.0.89` added. The mapping is valid only for the measured release, so a version mismatch degrades the stage rather than remapping silently. Rule mapping, each captured as fixtures under `renderer/tests/fixtures/static_gate/checker/`: `unresolved-reference` to unknown name, `missing-argument`, `unknown-argument` to unknown keyword, `invalid-syntax`, and `unresolved-attribute` to two identities distinguished only by message shape (object member vs module member). `invalid-argument-type` is adopted only in the measured `Scene.play` shape; other instances are counted as dropped, not reported under a borrowed identity.
- **Engine resolution by import binding.** A call is resolved from the AST's own import bindings, so `import manimgx as m` works. What cannot be named is counted unresolved. `MOBJECT_CLASS_NAMES` remains as a deliberately conservative list for two heuristics; its incompleteness yields no finding rather than a false one. Import allowlists are narrowed per engine in the gate, the JSONL entry point and `template_validation.py`.
- **Findings contract v2.** `scene-code-findings.schema.json` is a `oneOf`: v1 unchanged and still read (historical evidence keeps its meaning), v2 identified by engine id and version with no surface hash. v2 adds `CODE_UNKNOWN_ATTRIBUTE` (blocking), `checkerRule` for auditability, an optional `typeCheckHash` present only when the checker completed, and a required `stages` object. `keyword-surface` is not an allowed v2 source. `CODE_KEYWORD_IGNORED` is retained as an identity for historical documents; the gate does not emit it.
- **Severity.** Keyword severity follows the engine: ManimGX warns and renders (Decision 0037, preserving 0034), Manim CE raises and stays blocking. The schema refuses the crossed pairs. An incomplete stage can never yield `status: "passed"`.
- **Failure classification.** The classifier reads both streams. ManimGX prints `file:line: in function` frames with no `Traceback`, detected by a frame line plus an exception line together; `TypstError` maps to the existing `LATEX_ERROR` category with no advice to install LaTeX; `has no scene '<name>'` maps to `SCENE_CLASS_NOT_FOUND`; a missing asset still wins over the Python failure it arrives inside; `OUTPUT_PATH_TOO_LONG` (Decision 0042) is checked first, by error number. Four measured ManimGX failures are committed as fixtures.
- **Export gate.** The export loop now validates each scene before consulting its cache or rendering, so a blocking defect cannot be exported from a stale entry. A warning still exports. The preview path already did this.

## Divergences and additions

1. **Third stage `keywordCheck`.** RE-12 and the specification describe two stages (AST, type). The contract has three: `ast`, `typeCheck`, `keywordCheck`. Measured: Manim CE types constructors as `**kwargs: Any`, so no static checker can see an unaccepted keyword there (`ty` reports `All checks passed!` on `Circle(radius=1.0, fill_colour=BLUE)`). Deleting the surface fully replaces it on ManimGX and removes that check from the CE fallback. Rather than return a silence that reads as clean, `Engine.keywords_statically_typed` is false for CE, `keywordCheck` is `degraded` with a reason, a CE document can never claim an unqualified pass, and `gate_summary` carries the gap into repair instructions. The owner accepted this as a fallback limitation.
2. **Keyword severity is the accepted resolution of the original A2 conflict.** The ladder's done-when ("`ty` blocks a misspelled keyword before the render queue is reached") was not delivered and is not claimed. Per Decision 0037 the measured rule wins: on ManimGX `Circle(colour=BLUE)` exits 0 with the wrong colour, so it is a warning and the render proceeds. The checker's exit 1 on a keyword-only file is not a render outcome and is never used to gate.
3. **New rule identity.** `CODE_UNKNOWN_ATTRIBUTE` is added beyond the previous closed set, with an RE-09 category so the host can seed a repair from it. It is blocking because an unknown attribute or method fails the render with `AttributeError` (Decision 0037's table).
4. **Coverage re-measured, not carried over.** The corpus is 163 constructor calls with 3 unresolvable (v1: 160). The denominator changed because resolution is syntactic and now counts animation and helper classes the probed surface excluded. v1's 118-keyword figure is gone with the stage that produced it.
5. **Export path** is gated (above); this closes the gap the A2 design named.
6. **Latency.** Removing the in-agent import of the engine took the gate test suite from about 500 s to 82 s; one `ty` run measured 0.373 s against the old stage's 45 s budget.

## Not delivered by these commits

- **RE-13 (layout diagnostics as post-render advisory evidence)** has no implementation in the renderer: nothing parses or retains ManimGX's layout report or storyboard path. The specification stands, and the ledger must not mark it done.
- Real GX preview and final render through the host queue at 854x480/15 and 720p/1080p/1080p60, ffprobe evidence, and a CE fallback end-to-end pass (change task 6.2) were not performed here.
- Client device acceptance (gate 5) remains unmeasured (Decision 0038); the licensing question remains Decision 0036's.

## Consequences

- Stored v1 findings remain valid and readable; new gate output is v2. Consumers must branch on the schema version.
- A `ty` upgrade is a deliberate act: re-measure the fixtures, then bump `CHECKER_VERSION` (agent), the Rust runtime pin and the dev extra together.
- The CE fallback runs with a documented, reported detection gap rather than a hidden one.
