# H0 — Papermorph engine spike

Throwaway measurement of the vendored-runtime candidate for programme H (`OPENSPEC_HTML.md` §2.2), run
2026-12-22 on one Windows machine. This is evidence, not product code: nothing here is imported by the app.

**Outcome: gates 1–6 pass on Windows and gates 7–8 are measured, so the Papermorph engine is kept as the HTML runtime and
the HyperFrames fallback is not needed.** The owner approved that runtime on 2026-12-22 (Decision 0061).
H2 task 1.2 later measured [Intel macOS](evidence/h2-native-macos-2026-12-26.md)
and [duration-matched Windows ManimGX timings](evidence/h2-matched-windows-2026-12-26.md).

## What ran

| Item | Value |
|---|---|
| Runtime | `github.com/DozenTwelve/Papermorph` at `d4b436b81f733fcae8f7adf9214fd1df7b20b771`, `engine/` copied unmodified into a scratch book's `lib/` (MathJax as `lib/mathjax.js`, as its `engine.py --latex` does) |
| Browser | Playwright 1.66.1, Chromium 161.0.8219.4 (build 1260, headless shell); system Edge 159.0.4402.78 for gate 7 |
| Encoder | FFmpeg 7.1 (gyan.dev essentials), libx264 CRF 18, yuv420p |
| Manim baseline | ManimCE 0.22.0 via `renderer_agent.render_cli` (`EVS_RENDER_ENGINE_ID=manim-ce`); ManimGX is not installed on this machine |
| Machine | Windows 11 10.0.26300, AMD Ryzen 5 5600H (6 cores / 12 threads) |

Files: `h0.py` (all gates), `profile_capture.py` (where a frame's time goes), `pixel_diff.py` (gate 4 follow-up),
`book/` (the spike's own chapters: `ch01` and `ch02` are the corpus ports, `ch03` the exercise, `ch09` the containment
probe), `evidence/` (JSON results and two contact sheets). The engine copy, browsers and MP4s stay outside the repository.

Reproduce: clone Papermorph at `d4b436b8`; make `<spike>/book/lib` from its `engine/` plus `vendor/mathjax/tex-svg-full.js`
as `lib/mathjax.js`; copy `book/ch*` beside it; create `<spike>/outside/secret.png` (any image; gate 3's decoy); then in a
separate environment with `playwright numpy pillow` and `PLAYWRIGHT_BROWSERS_PATH` set:

```powershell
python -m playwright install --only-shell chromium
python h0.py --book <spike>\book --out evidence --media <spike>\media --fps 30 --height 1080 --repeats 2 --capture cdp-png --jobs 6 --layout --exercise
python h0.py --book <spike>\book --out evidence --media <spike>\media --fps 15 --height 480 --repeats 2 --capture cdp-png --jobs 4
python h0.py --book <spike>\book --out evidence --media <spike>\media --repeats 2 --capture cdp-png --jobs 6 --channel msedge --exercise
```

Rendering is by seeking, as Papermorph's `export.py` does: the page opens at `?beat=N&t=0`, each frame sets `P.t` and calls
`evalTo(t)`, the stage is captured as PNG over CDP (`Page.captureScreenshot`, `optimizeForSpeed`) and piped to FFmpeg.
Each of N worker pages steps through every frame time since its last capture, because a tween takes its start value when
first reached.

### Tooling regression checks

With `pytest` added to the separate spike environment, run from the repository root:
`python -m pytest evals/spikes/papermorph-engine/test_h0_tools.py -q`.
The tests cover browser-owned process evidence, failed queries, streamed paired-frame comparison,
zero/positive frame caps, invalid beat indices and context/report preservation on failure.
An opt-in Windows smoke uses a locally installed browser (`EVS_H0_LIVE_TESTS=1`, optionally
`EVS_H0_BROWSER_CHANNEL=msedge`); Edge here checks tooling, not suitability for MP4.

The process query starts from the launched browser's CDP-reported PID and includes only its
process tree (CIM on Windows, `/bin/ps` on macOS). Failed queries, missing command lines and
unsupported platforms fail instead of appearing clean. This records launch flags, not independent
proof of OS sandbox enforcement. The macOS query has mocked regression coverage and
passed the native H2 task 1.2 run. The retained 2026-12-22 gate reports are historical measurements.

For the duration-matched GX comparison, run the two Chromium presets above on the same
machine, then use `benchmark_gx.py --manimgx <pinned-cli> --html-reports <report-directory> --out <new-directory>`
with FFprobe on `PATH`. It ports the two corpus imports to ManimGX and calibrates the
closing hold in each scratch scene to match the HTML video duration to the nearest nominal
frame. It times two renders per preset after calibration. The report includes both video
stream durations and frame counts, since ManimGX may encode fewer frames during holds.

## Gates

| # | Gate | Result | Evidence |
|---|---|---|---|
| 1 | Beats run silent, fixed durations | **Pass.** `{ dur }` in a beat's fourth slot is native (`boot()` makes a `silent` timing); no audio request in any run | `requests.audio_requests: []`, `beats[].silent` |
| 2 | `equation_reveal` and `circle_transformation` port | **Pass, with approximations** (below) | `book/ch01`, `book/ch02`, `contact-ch0*.png` |
| 3 | Seek-based 1080p30 MP4 under containment | **Pass on Windows.** 1920×1080 yuv420p 30 fps; OS sandbox on; all seven network/file escape attempts contained (page storage stays writable, see below) | `h0-chromium-1080p30-cdp-png-j6.json` |
| 4 | Two exports identical in decoded frames | **Pass.** Decoded frames and MP4 bytes identical across runs, sessions, worker counts and capture methods. Residual raw-pixel jitter below | same, `pixel-diff-*.json` |
| 5 | Semantic IDs → visible boxes at known times; partial coverage reported | **Pass** once boxes are taken from visible leaves | `layout` in the 1080p JSON |
| 6 | Graded exercise offline, persistence disabled | **Pass** (Chromium and Edge) | `exercise` in the 1080p and Edge JSON |
| 7 | Chromium provisioning; system Edge instead | **Measured.** Pinned headless shell needed; Edge rejected for rendering | below |
| 8 | Render speed against Manim | **Measured against ManimCE.** HTML is faster at preview and about 3× slower per frame at final; ManimGX pending | below, `profile-capture-ch01.json` |

### 2 — port fidelity

Both scenes render with the same objects, layout and timing as the Manim originals, from engine primitives only:
`Write` became a fade (`show`), `GrowFromCenter` and `Create` stroke drawing (`draw` on `d`), `Circumscribe` a drawn
rectangle, `Indicate` a `pulse` plus a colour tween, and `Transform(circle, square)` a matched 96-point polygon morph
through `prog()` because the engine has no path-morph tween. TeX parts come from `\class{}` with `texPart()`, tweened on
opacity. One port first failed at load: it declared `R`, and the engine already exports about 150 short globals (`R`, `M`,
`T`, `G`, `P`, `S`, `E`, `F`, …).

### 3 — containment

Every browser: `chromium_sandbox=True` (no process ran with `--no-sandbox`), a fresh temporary profile per launch, an
offline context, a DNS sinkhole (`--host-resolver-rules=MAP * ~NOTFOUND`), a dead proxy, and a request filter that admits
only `file:` URLs under the approved root plus `data:`/`blob:`. Result of `ch09`'s attempts: HTTPS fetch, loopback fetch,
fetch and `<img>` of a real file outside the root, remote `<img>` and WebSocket were all blocked; `sendBeacon` returned
"queued" but its request was refused by the filter (listed as blocked). `localStorage` is writable on a `file:` render
page; the profile is discarded with the browser. The later Intel macOS run measured the
same browser controls. OS-level enforcement beyond Chromium's sandbox remains unverified.

### 4 — determinism and its residue

`ch02`'s 1080p30 MP4 has the same SHA-256 (`DF7329…97B4`) from a sequential Playwright-PNG run and from parallel
CDP-PNG runs hours apart. `ch01`'s MP4s are byte-identical too, but its raw captures are not: in 68 of 258 frames the same
two pixels on a MathJax glyph edge differ by at most 4/255 between runs. YUV 4:2:0 conversion absorbs them here; single
raster thread and no GPU rasterization reduce them (35 → 21 frames over the equation beat) but do not remove them.
System Edge 159 is not deterministic at all for either scene.

### 7 — provisioning

| Download | On disk | Time here |
|---|---|---|
| `playwright install --only-shell chromium` (headless shell build 1260, plus its FFmpeg/winldd helpers) | 323.5 MiB (291 files) + 4 MiB | 200 s |
| `playwright install chromium` (full Chromium and headless shell) | 1011 MiB | 132 s |

Times depend on the connection. Edge (channel `msedge`) launches under the same containment and runs the exercise
correctly, which matters for the app's WebView2 preview, but renders at about 3 fps and is not frame-deterministic, so it
cannot replace the pinned build for MP4 output.

### 8 — speed

| Scene | ManimCE preview 480p15 | HTML 480p15, 4 workers | ManimCE final 1080p30 | HTML 1080p30, 6 workers |
|---|---|---|---|---|
| `equation_reveal` (HTML 8.6 s, 258 frames at 30 fps) | 14.2 s | 9.7–10.4 s | 16.0 s | 51–55 s |
| `circle_transformation` (HTML 5.2 s, 156 frames) | 7.7 s | 5.7–5.8 s | 16.3 s | 30–31 s |

Seeking costs 3–5 ms a frame; capture is the cost. At 1080p a lossless PNG capture takes about 1.8 s by default and
0.31–0.38 s with `optimizeForSpeed`; JPEG takes about 0.1 s. `--enable-gpu` changes little. The HTML scenes are slightly
longer because each beat ends with the engine's 0.6 s hold after its `dur`.

## Consequences for the changes

- **H2.** Pin and provision the Chromium headless shell; do not use system Edge for MP4. Capture through CDP PNG with
  `optimizeForSpeed` and parallel worker pages; budget final timeouts at roughly 6–7 s of render per second of 1080p30
  video on this class of machine (JPEG intermediates would halve that at the cost of lossy frames). Cache identity must
  key on inputs (code, runtime hash, browser build, flags), never on output pixels. The JavaScript gate needs a
  reserved-name rule: generated scenes must not redeclare runtime globals. Serve render pages from an app-owned origin
  or disable storage rather than relying on `file:` pages.
- **H4.** Semantic IDs must be authored (or composer-emitted) on groups and `texPart` sub-parts; boxes come from visible
  leaves (opacity, `visibility`, undrawn strokes), and untagged visible content lowers coverage.
- **H5.** A sandboxed (`allow-scripts`, opaque origin) `file:` frame may load no local file at all, so the exercise
  preview must be served from an app custom scheme. With that, grading, `SecurityError` on storage, no parent access,
  no Tauri globals and reset on reload all held. Persistence is disabled by replacing `progress()` and by the opaque origin.
- **H7/H8.** A beat's on-screen length is `pre + dur + 0.6 s` hold; fitting and word timing must account for the hold.

## Not established

Linux containment and timings; behavior of real AI-written scenes; WebView2 itself
as the exercise host (only Edge through Playwright); fonts beyond the engine defaults and MathJax.

## Native macOS follow-up tooling (H2 task 1.2)

`run_acceptance.py` prepares a fresh scratch book from a clean checkout of the
approved commit, including `engine/vendor/mathjax/tex-svg-full.js`, runs two
preview/final captures and the exercise/containment controls, and retains provenance,
reports and videos. `test_acceptance.py` checks this tooling with synthetic controls;
it does not establish native macOS behavior.

The manual `html-h0-acceptance.yml` workflow uses the existing Intel macOS target.
The [successful native run](https://github.com/firasglai/Manim-X/actions/runs/52005675333)
used pinned encoder and probe binaries to avoid Homebrew setup delays.
See the [duration-matched Windows comparison](evidence/h2-matched-windows-2026-12-26.md)
for the task 1.2 benchmark and the [earlier Windows GX timings](evidence/gx-benchmark-windows-2026-12-26.md)
for the original corpus durations.
