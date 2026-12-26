# 0061: HTML as a second scene engine, on a vendored Papermorph runtime

Date: 2026-12-21

Status: Accepted; H2 manual rendering is implemented and archived as `2026-12-26-add-html-scene-engine`. Task 1.2 subsequently passed. Acceptance results are tracked in the [implementation ledger](../implementation-ledger.md). H3 composition is separate. Runtime approved by the owner on 2026-12-22 after the Windows H0 spike ([evidence](../../evals/spikes/papermorph-engine/README.md)): Papermorph `engine/` at `d4b436b8`, rendered with a pinned Chromium headless shell (system Edge rejected for MP4). Task 1.2 records [hosted Intel macOS browser evidence](../../evals/spikes/papermorph-engine/evidence/h2-native-macos-2026-12-26.md) and the [duration-matched Windows benchmark](../../evals/spikes/papermorph-engine/evidence/h2-matched-windows-2026-12-26.md).

Affected requirements: section 1 and section 2 (product is no longer Manim-only), principle 5.2 (scene code may be HTML and JavaScript), section 6 goals, section 10 architecture (a second isolated render process), section 13.2 (scene gains an engine), RE-01 to RE-13 (apply to the HTML engine), RE-07 and RE-12 (a JavaScript static gate), RE-11 (runtime hash in cache identity), section 17 (Chromium readiness), FR-030 to FR-039. Leaves EX-01 to EX-08 unchanged. Does not amend [Decision 0053](0053-manimgx-is-required-not-preferred.md), which still governs which Manim engine renders a Manim scene.

## Context

The product renders every scene with Manim. AI models write HTML, SVG and JavaScript more reliably than Manim code, and much of the static gate, API retrieval and ManimGX work exists to make up for that. A browser also reports the real position of every element (`getBoundingClientRect()`), which is the layout measurement the 2026-12-21 lesson-pipeline meeting needs and which Manim does not provide.

Papermorph (`github.com/DozenTwelve/Papermorph`, MIT) produces narrated, interactive maths lessons as static web pages and exports them to MP4. Its engine draws every frame as a pure function of beat time, so its exporter renders by seeking each frame in headless Chromium rather than recording playback, and the result is the same on every run.

Manim stays stronger for term-by-term equation morphing and 3D maths, and it is wired through about 320 files of this repository.

## Decision

- **Hybrid, not replacement.** Each scene has an engine, frozen on the scene. Manim scenes keep the ManimGX path unchanged.
- **The teacher chooses once per new scene.** Initial choices are Manim and HTML, explicitly selected or visibly inherited from the project default. The scene's kind is immutable; new scenes in the same lesson can choose different engines. Changing the project default affects later scenes only. No switch-engine or cross-engine-regeneration action is provided (owner clarification, 2026-12-22, superseding the 2026-12-21 regeneration direction). Manim means the verified ManimGX path; CE remains the explicit machine fallback under Decision 0053. A planner suggestion can inform an initial choice only.
- **The HTML runtime is a pinned, vendored copy of Papermorph's `engine/` folder**, with its MIT licence and MathJax's Apache 2.0 licence, under `renderer/html_runtime/`. It is never fetched at runtime. Local patches are recorded beside it.
- **HTML scenes render to MP4 by seeking.** One isolated headless Chromium subprocess, started from the existing FIFO render queue, opens the scene, seeks every frame and hands frames to FFmpeg. The resulting MP4 joins the unchanged normalize-and-concatenate export, so one sequence can mix engines.
- **Same process boundary as Manim, with browser-specific restrictions.** The isolated worker gets the RE-06 filtered environment and obeys RE-03 to RE-05 and RE-09. The pinned Chromium shell runs with its sandbox enabled, in a fresh offline browser context with service workers blocked and a deny-by-default resource route and CSP. Scene content receives only the explicitly staged bytes and pinned runtime from a synthetic origin. Generated JavaScript never runs in the persistent agent or in the app's main webview.
- **A JavaScript static gate** parses scene code before render and rejects network, dynamic-code and storage APIs. It is the HTML counterpart of RE-07 and RE-12.
- **Cache identity** includes code, mode/preset, immutable scene kind, verified runtime/browser identity, runtime bytes, capture/clock versions, frozen style binding and approved resource content. A later failure never overwrites the last successful preview.
- **HyperFrames was the H0 fallback candidate.** Windows H0 passed with Papermorph and the owner approved it, so no fallback is needed. A later platform failure requires a measured decision and an explicit revision of the affected plan.
- **Components remain separate from this iteration.** Embedding Manim-generated objects/animations within HTML is deferred. Complete scenes can still mix engines in a lesson.

## Alternatives rejected

- **Replace Manim entirely.** Throws away the tested ManimGX path and Manim's strengths for little gain over the hybrid.
- **Remotion.** Source-available licence that requires a paid licence above three people, plus a React build step. It offers no exercise runtime.
- **HyperFrames as the first choice.** A strong general renderer, but it would need a second runtime for exercises ([Decision 0062](0062-interactive-html-exercises.md)), and two runtimes drift apart in look.
- **Running the Papermorph skill inside the app.** The skill expects to run scripts, call TTS services, ask questions and start subagents. The app's model child is read-only and returns schema-validated JSON (PRD section 22.3, Decision 0060).

## Consequences

- The pinned Chromium headless shell becomes a render-time dependency, with a readiness check beside Python, Manim and FFmpeg. H0 gate 7 measured 323.5 MiB on disk and rejected system Edge for MP4 because it was slow and non-deterministic.
- The scene data model, scene schemas and static gate gain an engine branch. H3 adds HTML composition on the existing reviewed-proposal loop while keeping the saved scene engine immutable.
- See the [architecture](../architecture.md) and [setup and contracts](../html-scene-contracts.md) for the separate worker and readiness path.
- Principle 5.2 is amended to "editable Manim Python or HTML scene code".
- H1 integrates before H2 because both affect frozen style and render-cache identity. See Decisions 0064–0067 for the subsequent layout, chapter, retiming and recording contracts.

## Measured containment scope

The Windows probe verifies the browser's sandbox launch configuration and denies
HTTPS, loopback and local-file fetches, persistent web storage and access to a
native application bridge. This is a browser content boundary, not a separate
OS filesystem or network sandbox around the Python worker, browser executable
or FFmpeg. Those trusted executables still need access to their own binaries,
job files and system libraries. A missing, failed or mismatched probe keeps
HTML unready without preventing an otherwise ready Manim runtime from running.
