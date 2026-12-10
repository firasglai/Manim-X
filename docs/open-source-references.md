# Open-source references

This register records reviewed upstream commits, license boundaries, extracted concepts and explicit exclusions. Research entries are not runtime dependencies. An entry that names a runtime role is an application-owned pin of that package; EVS still does not vendor its source.

Last reviewed: 2026-10-22. ManimGX is added as the specified default render engine at the A0-measured pin. The BM25S, Generative Manim and Math-To-Manim pins are unchanged from the 2026-08-13 review.

## ManimGX

- Repository: <https://github.com/academa-labs/manimgx>
- Package: <https://pypi.org/project/manimgx/>
- Documentation: <https://manimgx.academa.ai>
- Reviewed release: `0.1.1` (2026-10-07)
- Reviewed tag commit: `0507708dc5d731478786de2f46ca8a1660d514d6`
- Runtime role: specified default render engine (ENG-02); invoked as an isolated `manimgx render` child. ManimCE 0.22.0 remains the provisioned fallback when the install-time device probe fails
- Declared compatibility: Python `>=3.13`; native wheels for macOS (arm64/x86_64), manylinux (aarch64/x86_64) and `win_amd64`; no `win_arm64` wheel
- EVS compatibility probe: A0 spike on native Windows 11, Python 3.13.15, `manimgx` 0.1.1 plus the eighteen-distribution set in `OPENSPEC_MANIMGX.md` §2.9; gate 5 on the client's virtualized Windows guest remains unmeasured
- License: MIT for ManimGX's own source; native wheels bundle x264 and are GPL-3.0-or-later as a whole; FFmpeg in those wheels is LGPL-2.1-or-later
- Decisions: [`0036-manimgx-wheel-licensing-position.md`](decisions/0036-manimgx-wheel-licensing-position.md) (open), [`0037-manimgx-unknown-keyword-severity.md`](decisions/0037-manimgx-unknown-keyword-severity.md), [`0038-gate-5-client-device-assumption.md`](decisions/0038-gate-5-client-device-assumption.md), [`0040-a1-implementation-gates.md`](decisions/0040-a1-implementation-gates.md)

Adopted boundary:

- exact `manimgx==0.1.1` pin plus the measured eighteen-distribution set, including `manimgx-fonts` and `manimgx-fonts-cjk`;
- CLI subprocess `manimgx render` with an explicit resolution, frame rate and `.mp4` name — never linking the engine into the host or the persistent agent;
- shipped static types consumed by pinned `ty==0.0.89` for the pre-render gate;
- Typst typesetting through the font packages, so the ManimGX path requires no LaTeX distribution;
- layout findings printed by the same render invocation, retained as advisory evidence (RE-13);
- install-time one-frame GPU probe, with ManimCE 0.22.0 provisioned only after a failed probe is verified;
- `PYTHONUTF8=1` on every render child;
- engine identity in the preview cache key, so a ManimCE output is never served as a current ManimGX render.

License and distribution limits:

- ManimGX source is MIT; the provisioned native wheel is GPL-3.0-or-later because it bundles x264. Whether first-run setup may place that wheel on every user's machine is [Decision 0036](decisions/0036-manimgx-wheel-licensing-position.md), still open. Implementation of A1 may proceed under [Decision 0040](decisions/0040-a1-implementation-gates.md); no build that provisions ManimGX is distributed until 0036 is answered;
- EVS does not vendor ManimGX source, wheels or fonts.

Compatibility and platform limits:

- Windows has no CPU renderer; success requires a usable Direct3D 12 device. Linux wheels bundle Mesa lavapipe; that fallback is not claimed on Windows;
- `win_amd64` only. Setup must not claim ARM64 support, install from source or assume that emulation works;
- constructor keywords ManimGX does not accept are silently ignored at render time, so they are a warning rather than a blocker ([Decision 0037](decisions/0037-manimgx-unknown-keyword-severity.md));
- A0 gate 5 is assumed, not measured ([Decision 0038](decisions/0038-gate-5-client-device-assumption.md)). The install probe and the ManimCE fallback carry that risk.

Excluded from the local pipeline:

- the Pyodide / WebGPU / `npm` embed path and any in-browser render;
- `self.say()` speech-sync as a product surface;
- unpinned `main` or a later `0.1.x`;
- the prompt-install `llms.txt` agent path as a substitute for first-run setup;
- substituting ManimGX for EVS isolation, the FIFO queue, RE-07 AST checks or the two approval gates;
- executing scene code inside the persistent agent.

## Manim Physics — retired

> **Retired by [Decision 0033](decisions/0033-retire-the-manim-physics-capability.md) on 2026-10-14.** The capability, its installer and its probe were removed; the plugin is no longer a dependency of any kind. The review below is kept as the record of what was evaluated and why, and its figures are the ones measured at the time (ManimCE 0.20.1, Python 3.11).

- Repository: <https://github.com/Matheart/manim-physics>
- Package: <https://pypi.org/project/manim-physics/>
- Reviewed release: `0.4.0` (2024-04-17)
- Runtime role: optional Physics-category capability
- Declared compatibility: Python 3.9-3.12 and Manim 0.18.x
- EVS compatibility probe: ManimCE 0.20.1, `manim-physics` 0.4.0, Pymunk 6.6.0, Shapely 2.1.2 and CFFI 2.1.1 on Windows/Python 3.11
- License: not declared in the 0.4.0 wheel metadata or repository root; redistribution review is required
- Decision: [`0015-visual-language-and-physics-capability.md`](decisions/0015-visual-language-and-physics-capability.md)

Adopted boundary:

- local user-installed runtime only; EVS does not vendor or redistribute plugin source or wheels;
- application-owned `manim-physics` capability name and 0.4.0 pin;
- Physics category plus approved scene-spec declaration plus dependency probe before code composition;
- exact `manim_physics` import exception while the existing AST, process, path and network restrictions remain active.

Compatibility and release limits:

- the published dependency metadata would downgrade Manim, so the bounded installer uses `--no-deps` for the plugin and installs reviewed compatible transitive versions separately;
- a real `Charge`/`ElectricField` render passed locally, but upstream does not claim Manim 0.20.1 support;
- packaging or redistribution stays blocked until license terms are clarified and native Windows/macOS acceptance is completed.

## BM25S

- Repository: <https://github.com/xhluca/bm25s>
- Package: <https://pypi.org/project/bm25s/>
- Reviewed version and tag: `0.3.10`
- Reviewed commit: `d2ed652bc853b3f787f0ea15d2aa20ed6b533098`
- License: Apache License 2.0
- Decision: [`0013-application-owned-latex-source-pack-and-lexical-retrieval.md`](decisions/0013-application-owned-latex-source-pack-and-lexical-retrieval.md)

Adopted concepts:

- sparse local BM25 indexing and deterministic per-document scoring;
- the explicit Lucene BM25 method;
- string-token indexing without a stemmer;
- persisted, reloadable index arrays under a disposable local cache.

Excluded concepts and extras:

- the high-level file loader, CLI, MCP server and hosted/Hugging Face integrations;
- bundled multilingual stop-word lists and optional stemming;
- network index sharing or remote corpus loading;
- BM25S metadata as application authority: EVS source packs and evidence bundles remain authoritative product-owned contracts.

## Generative Manim

- Repository: <https://github.com/marcelo-earth/generative-manim>
- Benchmark design: <https://github.com/marcelo-earth/generative-manim/blob/main/training/benchmarks/README.md>
- Reviewed commit: `2e7dd448394ff2d6ff8caad120f4dbc80185cba0`
- License: Apache License 2.0
- Decisions: [`0001-generative-manim-reuse.md`](decisions/0001-generative-manim-reuse.md), [`0002-typed-ai-planning-pipeline.md`](decisions/0002-typed-ai-planning-pipeline.md)

Concepts selected for deliberate reuse:

- frozen benchmark task suites and reproducible JSONL reports;
- render-success, required-pattern and animation-count evaluation;
- provider/prompt experiments and the linked Manim Awesome Skills collection;
- previously accepted renderer ideas: argument-array commands, class validation, aspect ratios, progress/errors and FFmpeg composition.

Excluded from the local pipeline:

- Flask routes and HTTP transport;
- Azure/cloud uploads and public media URLs;
- Docker deployment assumptions;
- provider routing and provider-specific artifact formats;
- direct prompt-to-code generation without typed planning and approval gates.

## Math-To-Manim

- Repository: <https://github.com/HarleyCoops/Math-To-Manim>
- Typed run models: <https://github.com/HarleyCoops/Math-To-Manim/blob/main/sol/models.py>
- Future Codex/Sol isolation reference: <https://github.com/HarleyCoops/Math-To-Manim/blob/main/docs/SOL_5_6_SILO.md>
- Layered evaluation reference: <https://github.com/HarleyCoops/Math-To-Manim/blob/main/docs/EVAL_STRATEGY.md>
- Reviewed commit: `fcad0674c9791690d47664492fd1a052024b63a0`
- License: MIT License
- Decisions: [`0002-typed-ai-planning-pipeline.md`](decisions/0002-typed-ai-planning-pipeline.md), [`0005-staged-codex-cli-and-scene-composer-boundary.md`](decisions/0005-staged-codex-cli-and-scene-composer-boundary.md)

Concepts selected for deliberate reuse:

- intent, prerequisite, curriculum, math, storyboard and scene-specification stages;
- run manifests, stage input hashes, cached/offline stages and bounded repair;
- scene specifications that resolve objects, timelines, constraints and acceptance checks before code generation;
- prompt isolation, per-run working directories, explicit session capture/resume, sanitized run ledgers and cancellation concepts from SOL_5_6_SILO;
- layered prompt/schema/pedagogy/visual/regression suites, runner-neutral cases, binary gates, separate judging and human audit concepts from EVAL_STRATEGY.

Excluded from the local pipeline:

- provider-specific Mythos and Sol orchestration;
- REST, MCP, cloud and public-service surfaces;
- one-scene whole-film assumptions;
- the upstream render boundary as a substitute for Educational Video Studio isolation controls.
- upstream provider/runtime code, judge implementation and baseline files.

## Educational Video Studio additions

The source pack, project-level style charter, two approval gates, immutable revision rules, stale propagation, portable artifact folder and complete default Manim template pack are product-owned additions. The Phase 4.2 template Python, metadata and thumbnails are original EVS work, not extracted from either upstream repository.

The schemas, fixtures, six charters, Codex adapter, checkpoint contracts, YAML evaluation suite and evaluator are original project code informed by documented upstream behavior. The implementation adapts isolation/run-ledger and layered-evaluation patterns without importing the upstream runtime, prompts, judge or baselines. No upstream source file, prompt implementation or template is vendored or imported. ManimGX is a provisioned engine pin, not extracted source: its repository, wheels and font packages stay upstream. If source is copied later, preserve the applicable copyright, license, attribution and modification notices.
