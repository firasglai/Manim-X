# H2 scene and renderer contracts

Scope: FR-030–039, FR-127/128, RE-01–13; EX-01–08 remain unchanged.
The desktop routes saved Manim and HTML scenes through the same render and
export controls. The editor displays HTML as source; the preview plays video.

`engineKind` is `manim` or `html`, fixed when a scene is created. It is
independent of the host's verified ManimGX/CE runtime. The latter still governs
only Manim scenes. A project v2 records `defaultSceneEngine` for future scenes;
changing it does not rewrite existing scenes. Legacy project v1 and scenes
without an engine kind retain their Manim interpretation and original source.
Unknown versions fail validation. Reading legacy data does not migrate it.

Scene v2 records `schemaVersion: 2` and `engineKind`. Manim requires a Python
class and `scenes/<id>.py`; HTML requires `entryPoint: BEATS`,
`scenes/<id>.html` and `scenes/<id>.manifest.json`, with no Python class.
Rust remains responsible for canonical paths and atomic writes. JSON Schema
does not compare two documents: `scene_contracts.match_render_request` additionally
checks scene ID, kind, saved source path and class/entry point, and rejects
stale HTML manifest/source identities. The agent applies that check to saved
HTML preview and export requests. The host resolves the target by saved scene
ID and rejects any request that disagrees with that target. The AI composition
and code-approval paths remain Manim-only in H2.

The internal render request and JSONL render params gain explicit v2 branches.
Legacy Manim requests retain their existing shape. Paths and manifests remain
host/agent internals; the frontend supplies bounded IDs and initial enum choices.

`html-scene-manifest.schema.json` v1 records the source SHA-256, scene ID,
`BEATS` entry point, approved Papermorph revision, runtime hash, pinned browser
build/version and Playwright version, policy/capture/clock/encoder identities,
resource content hashes and frozen style binding. A hand-authored unbound scene
uses the explicit `{ "kind": "unbound" }` identity. This never excuses missing
runtime or mandatory policy identity. A frozen HTML style uses the H1 manifest
with `engineKind: html`; an active project style is not substituted.

Each beat declares finite pre-animation, animation and hold durations in seconds.
The Papermorph hold is explicitly 0.6 seconds. Actions have unique IDs within a
beat and finite start/duration values inside its animation interval. Beat IDs
and resource paths are unique. Resources use relative `assets/` paths with
content hashes; URL schemes, traversal and backslashes are rejected. The worker
must separately verify canonical containment, file contents, source/runtime
agreement, resource/font/math readiness and exact frame timing before success.
Timing must remain finite; RE-04's existing preview/final render deadlines still apply.

The starter source carries those beat and resource declarations in an inert
`<script type="application/json" id="evs-scene">` block, separate from the
gated scene script. The internal `prepareHtmlScene` call reads canonical saved
bytes and derives the manifest without executing JavaScript. The host installs
the derived manifest next to the saved source only if the active project, scene
and source still match. Edit the declarations with their corresponding scene
timing and asset references; do not hand-edit renderer identity or hashes.

Runtime status and dependency reports v2 carry a separate `html` result. Their
existing readiness boolean continues to describe Manim. HTML readiness requires
verified identity and passed isolation; missing HTML does not disable Manim.
The public status has no executable, profile or runtime paths. Legacy status
and dependency documents remain readable. A platform with unmeasured containment
must report HTML isolation as `unverified` and readiness as false.

HTML findings use v3, with HTML parser/policy and renderer identity, source hash,
entry point, source locations and recoverable object IDs. There is no fabricated
Python class or GX type surface. An incomplete parse is blocking and supplies a
reason. The HTML gate runs before queue admission, before cache lookup, and before
browser execution. Historical findings v1/v2 keep their original meaning.

HTML previews use 854×480 at 15 FPS. Final HTML renders accept even dimensions
and 24, 30 or 60 FPS. The queue checks the saved source bytes, frozen binding,
approved resource hashes and verified renderer identity before comparing a
retained hash. The isolated worker also checks its staged inputs. The parent
requires the exact job-owned MP4 and independently checks that FFprobe can
decode the expected number of H.264/yuv420p frames in one silent video stream.
Only then can the FIFO install the preview/final media.

The worker uses the shared RE-04 deadline (default 60 seconds for an unknown
preview, 300 seconds for final; the host can supply a duration-scaled preview
deadline). Output probing has a separate 30-second bound. Missing verified HTML
components report `MISSING_DEPENDENCY` at `html-readiness`; invalid approved
resource bytes or frozen style report `MISSING_ASSET`. Parser or policy blockers
report `html-static-validation` with findings. Browser failures report
`UNKNOWN_ERROR` at `html-capture` with bounded diagnostics; an observed encoder
failure reports `FFMPEG_ERROR`. Missing, partial or invalid output reports
`UNKNOWN_ERROR` at `html-output-validation`. Cancellation and timeout do not
install replacement media.

For the optional Windows queue controls, point `EVS_HTML_BROWSER_ROOT` at an
already provisioned pinned browser directory and run
`python -m pytest renderer/tests/test_html_queue.py -k native`. The controls use
the managed shell and write isolated test outputs, not project media. The
repeat-render control compares both the worker's pre-encode PNG stream hash and
the decoded MP4 frames; equal render-cache keys alone do not prove determinism.

## Optional desktop setup

Complete normal Manim setup and make an FFmpeg build with `ffprobe` available
on `PATH`; HTML needs it to validate captured video. Open Settings → Video and choose
**Set up HTML runtime**. This is the only desktop action that
downloads the optional pinned packages and headless shell. Setup verifies
their identity and runs a built-in isolation probe before exposing `ready`.
If HTML setup is skipped or fails, existing Manim scenes are still usable.
Create a new scene with **HTML** as its engine and use Preview or the normal
lesson Export; changing the project default will not convert saved scenes.

Native macOS measurements remain unverified by owner instruction (2026-12-26).
The optional manual `html-h0-acceptance.yml` workflow and `run_acceptance.py`
prepare reproducible evidence; neither has been executed on macOS by this increment.
