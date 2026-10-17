# Open-source references

This register records reviewed upstream commits, license boundaries, extracted concepts and explicit exclusions. Upstream repositories are research sources, not runtime dependencies.

Last reviewed: 2026-08-13. The reviewed main revisions still matched the pinned commits below, so the immutable pins remain unchanged.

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

The schemas, fixtures, six charters, Codex adapter, checkpoint contracts, YAML evaluation suite and evaluator are original project code informed by documented upstream behavior. The implementation adapts isolation/run-ledger and layered-evaluation patterns without importing the upstream runtime, prompts, judge or baselines. No upstream source file, prompt implementation or template is vendored or imported. If source is copied later, preserve the applicable copyright, license, attribution and modification notices.
