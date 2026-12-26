# H2 task 1.2 — Native Intel macOS measurements

[GitHub Actions run 52005675333](https://github.com/firasglai/Manim-X/actions/runs/52005675333)
passed on macOS 15.8.3 x86_64 with four logical CPU threads. The pinned
Papermorph revision was `d4b436b81f733fcae8f7adf9214fd1df7b20b771`.
Python 3.13.17, Playwright 1.66.1, Chromium headless shell 161.0.8219.4
(build 1260) and FFmpeg 7.1 ran the fixed-density H0 harness. The harness
SHA-256 was `57aae42647c775802b0a5c4fdf13d098f8e71ea781ce7408c87bb0d37ffacc5d`.

| Scene | Preset | Frames per render | Two wall times | Decoded frames |
|---|---|---:|---:|---|
| Equation reveal | 854×480 at 15 FPS | 129 | 27.89 s, 23.40 s | Identical |
| Circle transformation | 854×480 at 15 FPS | 78 | 15.48 s, 14.34 s | Identical |
| Equation reveal | 1920×1080 at 30 FPS | 258 | 42.03 s, 51.59 s | Identical |
| Circle transformation | 1920×1080 at 30 FPS | 156 | 27.59 s, 26.44 s | Identical |

Both presets used silent beats and produced yuv420p with the requested frame
rate and exact frame count. The browser-owned `/bin/ps` query found three
processes and no `--no-sandbox` flag. HTTPS and loopback fetches, remote and
outside-root images, outside-root file fetches, WebSocket and the queued beacon
were blocked. The exercise graded both answers, lost scores on reload and
blocked storage and parent access in an opaque-origin iframe. The iframe
exposed no Tauri globals and logged no JavaScript errors.

This measures the H0 browser boundary and exercise fixture on hosted Intel
macOS. Render pages in the spike use writable per-profile file-origin storage.
The packaged desktop workflow, Apple Silicon and OS-level confinement of the
trusted worker executables remain unverified by this run.

The workflow artifact `html-h0-macos-52005675333` holds provenance, reports and
eight MP4s. The downloaded reports passed the checker again locally. A separate
local FFmpeg decode matched the reported per-frame hashes for all eight videos.

| Report | SHA-256 |
|---|---|
| `h0-chromium-480p15-cdp-png-j4.json` | `fbe5ef91a0c6fc4d435c267608168fcabdc4a9261b869b982a6f6374ecaeee60` |
| `h0-chromium-1080p30-cdp-png-j6.json` | `db3b40ad297f45bea7c20d8589abcfa50046b555c30cfa5f9a233dea2877ce3e` |
