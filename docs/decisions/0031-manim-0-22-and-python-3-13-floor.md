# 0031: ManimCE 0.22.0 and a Python 3.13 floor

Date: 2026-10-14

Status: Implemented locally; automated suites pass. Native first-run acceptance on a clean Windows machine is pending.

Affected requirements: FR-086 (application-owned validation and the project Manim version), FR-098 (Physics capability — the gap widens, see below), GRT-05 (pinned reference templates), PRD sections 17.3–17.4 (supported environment and dependency bundling), NFR-05–06. Amends the pins recorded in Decision 0030 and the engine pin asserted in Decision 0015.

## Context

The renderer pinned `manim==0.20.1` and `requires-python >=3.11`. Upstream ManimCE had reached **0.22.0 (8 October 2026)**, four releases ahead: 0.21.0 and 0.22.0 both landed after the pin. The pinned version was accumulating a backlog of upstream fixes in geometry, hashing and typing with no offsetting benefit, and the Python floor was two minor releases behind what a current ManimCE build is exercised against.

Two facts separate the two halves of this change, and were established by measurement rather than assumed:

- `manim==0.22.0` declares `requires-python >=3.11`. The Manim upgrade therefore does **not** force a Python bump; the two are independent decisions that are being taken together.
- The machine carried only CPython 3.11, but the application does not depend on a system interpreter: Decision 0030 provisions a managed CPython through bundled `uv`. Raising the floor is a constant in `python_runtime.rs` plus CI and documentation, not a new install burden on the client.

`manim-physics` 0.4.0 (April 2024) declares `manim >=0.18.0,<0.19.0`. It therefore did **not** support 0.20.1 either — `renderer/scripts/install-physics-capability.ps1` exists precisely to force it in against its own metadata. Upgrading widens a gap that was already open; it does not create one. Replacing that capability with hand-computed motion is a separate increment and a separate record.

## Decision

- **`manim==0.22.0` is the application-owned renderer version.** `requires-python` rises to `>=3.13`; `PYTHON_VERSION` and the `supported_version` gate in `python_runtime.rs` rise to 3.13, so an interpreter below it reads as `Unsupported` at setup rather than failing later at render time.
- **One environment, not two.** The repository keeps a single `.venv`, provisioned by the same bundled `uv` the application ships, with `EVS_PYTHON_BIN` unchanged as the escape hatch.
- **The Manim pin becomes one constant.** `python_runtime::MANIM_VERSION` is now `pub` and is read by `project_manager` (new-project engine version), `reference_template_library` (descriptor and integrity check) and the `template_library` tests. Four independent string literals previously had to be edited in step for a version bump; the next bump edits one.
- **The composer charter is a new revision.** `07-manim-scene-composer.md` names the renderer version in its mission, so the version change is a charter change: version 10 → 11, a fresh SHA-256 in `scene-composer-manifest.json`, and `promptTemplateVersion` `phase7-v10-pinned-follow-up` → `phase7-v11-manim-0-22`, added to the `scene-code-proposal` enum. Offline rehearsal still passes.
- **Historical records are not rewritten.** Decisions 0015 and 0030, the `manim-physics` compatibility probe in `docs/open-source-references.md` and past ledger entries keep their 0.20.1 / 3.11 figures: they record what was true when written. Only live contracts, pins and prose move.

## Consequences

- A client on Python 3.11 or 3.12 is now told at setup that the interpreter is unsupported, and the bundled `uv` path provisions 3.13 for them. This is a stricter gate than before, which is the point: the previous floor admitted interpreters the renderer is no longer validated against.
- `manim-physics` is further out of contract. It was already unsupported, and this increment does not pretend otherwise; the capability is being removed in its own increment rather than silently carried.
- Reference template descriptors now declare `0.22.0`. The scene sources are unchanged and their hashes unchanged, so the bundled integrity check still passes.
- `templates/default-pack` descriptors declare `0.22.0`, so both `descriptorHash` entries in the pack manifest were recomputed. A project created before this change keeps its own `engine.version` and its templates read as incompatible — the existing, intended behaviour for an engine mismatch.
- One pre-existing failure is now documented rather than discovered twice: the `logarithms` reference scene exceeds the 60-second preview timeout on **both** 0.20.1/3.11 and 0.22.0/3.13. It is not a regression from this change, and Decision 0021's duration-aware timeout is where it belongs.
