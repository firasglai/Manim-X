# 0042: A refused output path is its own render error, proved before the render

Date: 2026-10-21

Status: Implemented; automated suites pass, and the original real-world failure now reports the new category in 29 ms.

Affected requirements: **RE-09 (amended — one category added to the fixed vocabulary, `OUTPUT_PATH_TOO_LONG`, with a named mapping rule)**, RE-01 (one isolated Manim subprocess per render — this failure is reported before that subprocess starts), the Phase 7 repair boundary (`docs/prd.md` section 19 — the new category joins dependency, FFmpeg, cancellation and agent-infrastructure as diagnostic-only, never eligible for AI repair), NFR-04 (portability — a project folder's location can now be refused with a reason instead of a traceback). Related: Decision [0041](0041-the-gate-never-imports-manim-in-the-agent.md), the investigation that surfaced this.

## Context

Manim writes each animation to `media/videos/scene/<height>p<fps>/partial_movie_files/<Class>/uncached_00000.mp4` under the job root, which is about sixty characters below `<project>/logs/render-jobs/<jobId>`. On Windows a project folder deep enough to push that past MAX_PATH fails inside Manim's own file writer, and what reached the user was:

```
category: MISSING_ASSET
phase:    asset-load
message:  Manim could not render the scene.
details:  FileNotFoundError: [WinError 206] Nom de fichier ou extension trop long: '…partial_movie_files\BasicCircle'
```

Three things wrong with that. The category is untrue — no project asset is missing. `MISSING_ASSET` is repair-eligible, so the interface offers an AI repair that cannot possibly help and that consumes one of the two attempts allowed per proposal. And the user pays for a full render before learning anything, with a forty-line traceback as the explanation, whose operating-system description is localized.

The remedy is not in the scene's code. It is the project's location.

## Decision

- **`OUTPUT_PATH_TOO_LONG` is added to RE-09's vocabulary.** The PRD calls that vocabulary fixed, and this record is the divergence: none of the twelve existing categories is true here. `MISSING_ASSET` is about a project asset, `MANIM_RUNTIME_ERROR` and `PYTHON_RUNTIME_ERROR` are repair-eligible and would send a model after an unfixable cause, and `MISSING_DEPENDENCY` is reserved for an engine identity that cannot be verified, where no subprocess starts at all. The guidance the fixed vocabulary exists to enforce — "mapped only according to demonstrated causes", never an invented one — is honoured by naming a cause that was measured, not guessed.

- **It is diagnostic-only.** `repairable_render_category` does not list it, which is asserted by test, and the frontend's repairable set mirrors that. A failure whose remedy is "move the project" never reaches the composer.

- **The refusal is proved, not predicted.** Before the scene subprocess starts, the engine creates the exact file Manim is about to need — the deepest partial-movie file, at the path Manim resolves, with the extended-length prefix stripped the way the child sees it — and removes it again. A system that accepts long paths creates it, and the render proceeds untouched. Only a system that refuses it reports this category, so there is no false refusal and no guess about what the platform allows.

- **The length is consulted only after a refusal.** Windows reports an over-long path as `WinError 206`, but as `WinError 3` when the component it could not create is an intermediate one, so the error number alone cannot decide. The engine treats a refusal as a length problem when the number says so (`WinError 206`, or POSIX `ENAMETOOLONG`) or when the path it was refused is at least MAX_PATH. Because that test runs only after the operating system has already refused the exact file, the limit is never used to pre-judge a path.

- **The stderr classifier learns the same cause**, before its missing-asset rule and by error number rather than by message, for a refusal that still reaches the engine from somewhere the probe does not cover — a deeper path from a Tex probe, for instance.

- **The message names the remedy.** The failure reports the path, its length in characters, the operating system's own refusal, and "Move the project to a shorter path and render again." Evidence `phase` is `output-path`, which separates it from `asset-load` in the fingerprint that repair history and diagnostics are keyed on.

Rejected alternatives:

- *Keep `MISSING_ASSET` and only improve the message.* It would still offer an AI repair for a cause code cannot fix.
- *Refuse the render by measuring the path against MAX_PATH up front, with no filesystem probe.* Simpler, and wrong on any machine with long paths enabled: it would refuse renders that work today.
- *Shorten the engine's own layout — hash the job id, drop a directory level.* It buys about forty characters and changes the render-identity paths that RE-11's cache and the preview-identity rules are built on. A real option if the limit is hit at ordinary project depths; not justified to avoid naming a failure correctly.
- *Enable long paths for the user.* The application does not change system settings (and it would need a manifest change plus a registry flag). Telling the user where the problem is and letting them move the folder is the honest bound.

## Consequences

- The original failure now reports `OUTPUT_PATH_TOO_LONG` / `output-path` in 29 ms with an actionable message, where it previously spent about 5 seconds to report `MISSING_ASSET` with a traceback.
- Every render pays one extra `mkdir` plus one empty-file create and delete inside the job directory it was about to use. Measured against a 5.4-second preview render: not detectable.
- One directory chain is left behind in the job root after the probe. Manim reuses it, and `_cleanup_temporary_media` removes it with the rest of the media directory.
- A project root so long that even the job directory cannot be created still surfaces as the job wrapper's `AGENT_ERROR`. The probe covers every root that can create a job directory at all, and the media path is strictly deeper, so it is always the one that fails first as a root grows. Reporting that outer case through the same category would need `RenderResult`'s required stdout and stderr paths to become optional, which is not worth it for a root no project could have been created in.
- `OUTPUT_PATH_TOO_LONG` is a new string on the wire. Nothing validates render-error categories against a closed enum — the frontend types `category` as `string`, and no JSON schema carries the list — so an older build shows it as an unrecognised, non-repairable failure with its message intact.
