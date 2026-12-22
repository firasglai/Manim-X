# 0062: Interactive HTML exercises as a second kind of output

Date: 2026-12-21

Status: Accepted as direction; specified in [`OPENSPEC_HTML.md`](../../OPENSPEC_HTML.md) (H5, placed in chapters by H6); not implemented.

Affected requirements: section 1 (the product makes exercises as well as videos), section 6 goals, section 7 non-goals (clarified below), section 16 (a non-video export), section 18 (new ID-only Tauri commands), section 22.6 AI non-goals (AI-written exercise code), NFR-07 (no learner data leaves the machine). New FR and EX identifiers are assigned when H5 is archived.

## Context

The owner wants teaching material that the learner interacts with, as in Papermorph's elementary algebra book, where quick checks and practice sit inside the picture and grade the mathematics rather than the string. An MP4 cannot be interactive: the viewer can only play, pause and seek. Papermorph's own exporter drops question beats from the video and ends on a card pointing to the interactive page.

The owner confirmed on 2026-12-21 that lessons are watch-only videos and that questions exist only in exercises.

## Decision

- **An exercise is interactive HTML and nothing else.** It is never rendered to MP4, and no lesson video contains a question or pauses for input.
- **One runtime and one style.** Exercises use the vendored Papermorph runtime from [Decision 0061](0061-html-scene-engine.md) and the project style from [Decision 0063](0063-one-project-style-for-every-engine.md), so they look like the HTML scenes.
- **Answers are computed in code.** An exercise records its questions, accepted answers and grading rule. Numeric and algebraic answers are checked by value, not by string match.
- **Placement.** An exercise always belongs to a chapter. A chapter may have none, one after any lesson, one at the end, or any mix. Until chapters exist (H6), a project is one implicit chapter.
- **Content source.** Exercise blocks in the chapter's `.tex` are used when present; otherwise the AI writes the exercise from the chapter's lessons. Either way the teacher approves the questions and answer key before the HTML is generated.
- **Preview in a sandbox.** The app shows an exercise in an iframe with `sandbox="allow-scripts"`, a strict content security policy, no network and no access to Tauri IPC. Generated JavaScript never runs in the app's main webview origin.
- **Export is a static folder.** Rust writes the accepted exercise and approved runtime/resources into the project's export directory. It opens offline in supported desktop browsers with no accounts or server. Standard HTML is intended for later mobile-WebView embedding; building and verifying that separate client is deferred.
- **Beta interaction has ephemeral state only.** Answers, scores and feedback exist in memory during the current session and reset on reload. Disable upstream progress persistence explicitly in preview and export; do not rely on storage exceptions. Teacher authoring revisions and approvals remain durable (owner clarification, 2026-12-22).

## Non-goals, clarified

- No learner accounts, progress server, analytics or result upload, and no progress saved in the browser. Progress tracking belongs to a separate client platform that will hold the videos and exercises (owner, 2026-12-21).
- No video version of an exercise, ever (owner, 2026-12-21).
- No hosting or publishing; the teacher hosts the exported folder if they want.
- No questions inside lesson videos.
- No SCORM package yet; it is a later candidate.
- These do not reopen section 7's non-goals on authentication, cloud or collaboration.

## Consequences

- A new exercise schema, an exercise composer charter, a sandboxed preview component and an export path are added in H5.
- Exercise approvals follow the existing rules: immutable revisions, frozen approvals, staleness when a linked lesson changes.
- Section 16's export requirements gain a non-video branch at archive.
