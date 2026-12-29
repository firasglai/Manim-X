# Decision records

Create a dated Markdown file here when implementation intentionally diverges from the canonical PRD, and when a decision or an open question the PRD depends on is not settled by the PRD itself. Include context, decision, consequences, and affected requirement IDs, then link it from `docs/implementation-ledger.md`.

## Accepted records

- [0064: HTML layout evidence and selected-element chat](0064-html-layout-evidence-and-selected-element-chat.md) — Programme H4; implemented, native live-frame acceptance pending.
- [0065: Chapters, lessons and reviewed source updates](0065-chapters-lessons-and-reviewed-source-updates.md) — Programme H6 specification; not implemented.
- [0066: Reviewed proportional scene retiming](0066-reviewed-proportional-scene-retiming.md) — Programme H7 specification; not implemented.
- [0067: Local script timing and AI generation](0067-local-script-timing-and-ai-generation.md) — Programme H8 specification; not implemented.

- [0059: Project scene suggestions and readable interview messages](0059-project-scene-suggestions-and-interview-layout.md)

- [0058: Native storyboard content in Codex Checkpoint 2](0058-native-storyboard-production-transport.md)

- [0001: Generative Manim reuse](0001-generative-manim-reuse.md)
- [0002: Typed AI planning pipeline](0002-typed-ai-planning-pipeline.md)
- [0003: Offline specialist charters](0003-offline-specialist-charters.md)
- [0005: Staged Codex CLI adapter and Manim Scene Composer](0005-staged-codex-cli-and-scene-composer-boundary.md)
- [0006: Sol checkpoints and Phase 5 evaluation](0006-sol-checkpoints-and-phase5-evaluation.md)
- [0007: Task-scoped single-scene planning, composition, and rendering](0007-task-scoped-single-scene-workflow.md)
- [0008: Project-scoped style and phased scene specifications](0008-project-style-and-phased-scene-specs.md)
- [0010: Task-owned model/effort and scene-grouped chat navigation](0010-task-model-effort-and-scene-chat-navigation.md)
- [0011: Codex-style project tree and main-sidebar toggle](0011-codex-project-tree-and-main-sidebar-toggle.md)
- [0012: Compact sidebar scene deletion](0012-compact-sidebar-scene-delete.md)
- [0013: Application-owned LaTeX source pack and lexical-first retrieval](0013-application-owned-latex-source-pack-and-lexical-retrieval.md)
- [0014: Minimal shell hides Timeline and ProjectBar](0014-minimal-shell-hides-timeline-and-project-bar.md)
- [0015: Structured visual language and bounded Manim Physics capability](0015-visual-language-and-physics-capability.md) — the physics capability was retired by [0033](0033-retire-the-manim-physics-capability.md)
- [0016: Recoverable draft-chat deletion](0016-recoverable-draft-chat-deletion.md)
- [0017: Code-only follow-ups for completed generated scenes](0017-code-only-scene-follow-ups.md)
- [0019: Pinned Preview moments on Sol/Terra code follow-ups](0019-sol-terra-pinned-follow-up-frames.md)
- [0020: Chat hides Manim source](0020-chat-hides-manim-source.md)
- [0022: Conversational Plan mode before typed artifacts](0022-conversational-plan-mode.md)
- [0025: Scene-owned files use the operating-system trash](0025-scene-files-use-os-trash.md)
- [0028: Tagged release channel and private-repository client distribution](0028-release-channel-and-client-distribution.md)
- [0030: Bounded first-run probing, a component stepper, and bundled `uv`](0030-bounded-first-run-setup-and-bundled-uv.md)
- [0031: ManimCE 0.22.0 and a Python 3.13 floor](0031-manim-0-22-and-python-3-13-floor.md)
- [0032: Retire the visual QA critic, keep pin-current-frame](0032-retire-the-visual-qa-critic.md)
- [0033: Retire the manim-physics capability; Physics scenes compute their own motion](0033-retire-the-manim-physics-capability.md)
- [0038: A0 gate 5 is assumed, not measured; the install probe and the ManimCE fallback carry the risk](0038-gate-5-client-device-assumption.md)
- [0039: Retire both template systems; tombstone their persisted keys](0039-retire-the-template-systems.md)
- [0040: A1 implementation proceeds on the owner's decision; the recorded gates it does not close](0040-a1-implementation-gates.md)
- [0041: The pre-render gate never imports ManimCE in the agent's process](0041-the-gate-never-imports-manim-in-the-agent.md)
- [0042: A refused output path is its own render error, proved before the render](0042-a-refused-output-path-is-its-own-render-error.md)
- [0043: The renderer agent's stderr is drained, not discarded](0043-the-agent-s-stderr-is-drained-not-discarded.md)
- [0044: A2 as shipped: engine-dispatched rendering, a `ty` static gate and a v2 findings contract](0044-a2-render-backend-and-static-gate-as-shipped.md)
- [0045: Engine API evidence is application-prepared technical provenance, not an educational source](0045-engine-api-evidence-is-application-prepared-technical-provenance.md) — A3; PRD absorption deferred to archive; J1 charter rewrite stays an open release gate
- [0068: Studio shell look and app-wide theme model](0068-studio-shell-look-and-theme-model.md) — accepted; OpenSpec change `redesign-studio-shell` is in progress.

## Open — awaiting a decision

- [0036: The licensing position of the provisioned ManimGX wheel](0036-manimgx-wheel-licensing-position.md) — decides nothing; blocks distribution of any build that provisions ManimGX until the application owner answers it. Implementation proceeds under [0040](0040-a1-implementation-gates.md)

## Superseded

- [0004: Project-local copy-on-creation template libraries](0004-portable-project-template-library.md) — superseded by [0039](0039-retire-the-template-systems.md)
- [0009: Separate global AI references from project templates](0009-global-reference-templates-and-task-category.md) — superseded by [0039](0039-retire-the-template-systems.md)
- [0018: Experimental render-aware visual QA critic](0018-render-aware-visual-qa-critic.md) — superseded by [0032](0032-retire-the-visual-qa-critic.md)
- [0023: User-initiated global reference video preview](0023-reference-template-video-preview.md) — superseded by [0039](0039-retire-the-template-systems.md)

## Specified, not yet implemented

- [0061: HTML as a second scene engine, on a vendored Papermorph runtime](0061-html-scene-engine.md) — programme `OPENSPEC_HTML.md` (H2, H3); Papermorph `d4b436b8` and pinned Chromium headless shell approved after Windows H0 on 2026-12-22; H2 task 1.2 records the Intel macOS H0 checks and Windows ManimGX comparison.
- [0062: Interactive HTML exercises as a second kind of output](0062-interactive-html-exercises.md) — programme `OPENSPEC_HTML.md` (H5, H6).
- [0063: One project style for every engine and every exercise](0063-one-project-style-for-every-engine.md) — programme `OPENSPEC_HTML.md` (H1).

- [0060: Cursor CLI as a third agent engine, and prompt records for every engine](0060-cursor-cli-agent-engine.md) — OpenSpec change `add-cursor-cli-agent-engine`; Windows CLI behavior measured, macOS login under the profile override pending; **on hold** since 2026-12-21 while programme H is specified (implementation partially in progress).

- [0049: Project plan preset selection](0049-project-plan-preset-selection.md) — implemented locally; native/live acceptance pending.

- [0048: Source-derived visual preset packages](0048-source-derived-visual-preset-packages.md) — authoring packages delivered; project/runtime activation deferred.

- [0024: Project soundtrack and sequence layout](0024-project-soundtrack-and-sequence-layout.md)
- [0034: A pre-render static validation gate, generated per pinned Manim version](0034-pre-render-static-validation-gate.md)
- [0035: Project-scoped educational planning, amending Decision 0003 on stage ownership and gate placement](0035-project-scoped-educational-planning.md)
- [0037: An unsupported ManimGX constructor keyword is a warning, not a blocker](0037-manimgx-unknown-keyword-severity.md)
- [0050: Pre-proposal automatic correction of a rejected scene-code source](0050-pre-proposal-auto-repair.md) — backend, desktop display of the rejected evidence and the bounded manual "Fix with AI" action implemented; a live model run and native acceptance are pending.
- [0047: The project educational plan, first slice of Decision 0035 (B2) as shipped](0047-project-educational-plan-first-slice.md)
- [0039: Per-role model selection, an unverified GPT-6.1, and a Tailwind/Radix Settings surface](0039-per-role-model-selection-and-settings-redesign.md)
- [0051: Transition playback uses the rendered sequence preview](0051-transition-playback-uses-rendered-preview.md)
- [0052: Licence enforcement in the Tauri host, by signed offline-verifiable token](0052-licence-enforcement-in-the-host.md) - deviates from the section 7 non-goal on auth; the gate sits at agent startup, with 16 tests including a real signed fixture checked against the verify.mjs oracle.
- [0053: ManimGX is required; the Manim CE fallback is offered, never substituted](0053-manimgx-is-required-not-preferred.md) - amends ENG-04's automatic fallback, and sharpens the open Decision 0036 without resolving it.
- [0054: A native Intel macOS build, unsigned, beside the Windows build](0054-native-macos-x86_64-build.md) - answers OPENSPEC_MANIMGX §11 q1 (Intel) and q2 (yes); FFmpeg given a stable name; `~/.mx/runtime` on macOS; fixed Finder-launch PATH list. Decision 0036 still blocks distribution.
- [0056: Require visual API coverage and reject executable failure stubs](0056-required-visual-api-coverage.md) - bounded reference coverage before composition; rejects unconditional failure stubs before proposal review/rendering.
- [0057: Native desktop regressions and real ManimGX frame acceptance](0057-desktop-and-render-acceptance.md) - debug-only Tauri driver, deterministic native approval tests, current-state diagnostic display, and separate GPU video checks.
- [0069: Every ManimGX prompt carries the engine's migration guide, and retired names warn](0069-engine-guide-and-retired-name-warnings.md) - A3; guide outside ranked evidence, new `CODE_DEPRECATED_API` warning, and the measured `np` rule where the docs disagree with the pinned wheel.
