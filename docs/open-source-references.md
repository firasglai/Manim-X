# Open-source references

This register records reviewed upstream commits, license boundaries, extracted concepts and explicit exclusions. Upstream repositories are research sources, not runtime dependencies.

Last reviewed: 2026-08-03. The reviewed `main` revisions still matched the pinned commits below, so the immutable pins remain unchanged.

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
- Reviewed commit: `fcad0674c9791690d47664492fd1a052024b63a0`
- License: MIT License
- Decisions: [`0002-typed-ai-planning-pipeline.md`](decisions/0002-typed-ai-planning-pipeline.md), [`0005-staged-codex-cli-and-scene-composer-boundary.md`](decisions/0005-staged-codex-cli-and-scene-composer-boundary.md)

Concepts selected for deliberate reuse:

- intent, prerequisite, curriculum, math, storyboard and scene-specification stages;
- run manifests, stage input hashes, cached/offline stages and bounded repair;
- scene specifications that resolve objects, timelines, constraints and acceptance checks before code generation;
- prompt-isolation concepts from `SOL_5_6_SILO.md`, deferred to a later local Codex CLI phase.

Excluded from the local pipeline:

- provider-specific Mythos and Sol orchestration;
- REST, MCP, cloud and public-service surfaces;
- one-scene whole-film assumptions;
- the upstream render boundary as a substitute for Educational Video Studio isolation controls.

## Educational Video Studio additions

The source pack, project-level style charter, two approval gates, immutable revision rules, stale propagation, portable artifact folder and complete default Manim template pack are product-owned additions. The Phase 4.2 template Python, metadata and thumbnails are original EVS work, not extracted from either upstream repository.

The schemas, fixtures and six Phase 4C charters are original project code informed by documented upstream behavior. The frozen JSONL evaluation/reporting approach selectively adopts reproducibility concepts without copying provider runtimes or prompt implementations. `SOL_5_6_SILO.md` informs the planned Codex CLI isolation and prompt-evaluation boundary only. No upstream source file, prompt implementation or template is vendored or imported. If source is copied later, preserve the applicable copyright, license, attribution and modification notices.
