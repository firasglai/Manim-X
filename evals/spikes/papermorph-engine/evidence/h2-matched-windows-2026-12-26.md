# H2 task 1.2 — Duration-matched Windows render timings

Windows 11 build 26300 (AMD64), Papermorph `d4b436b81f733fcae8f7adf9214fd1df7b20b771`,
Playwright 1.66.1, Chromium headless shell 161.0.8219.4, FFmpeg 7.1 and
ManimGX 0.1.1. Two timed runs per scene, engine and preset on the same host.
HTML used four capture pages for preview and six for final. Chromium
captured at a fixed device scale and encoded H.264 with CRF 18. ManimGX
used its CLI with CRF 23 and included its storyboard generation in wall
time. Both used the medium encoder preset.

| Scene | Preset | Video duration | HTML wall seconds | ManimGX wall seconds | Encoded frames (HTML / GX) |
|---|---|---:|---:|---:|---:|
| Equation reveal | 854×480 at 15 FPS | 8.600 s | 16.37, 15.69 | 2.627, 2.615 | 129 / 91 |
| Equation reveal | 1920×1080 at 30 FPS | 8.600 s | 27.45, 26.53 | 3.299, 3.289 | 258 / 181 |
| Circle transformation | 854×480 at 15 FPS | 5.200 s | 10.00, 9.35 | 2.122, 2.104 | 78 / 62 |
| Circle transformation | 1920×1080 at 30 FPS | 5.200 s | 16.91, 17.26 | 2.962, 3.019 | 156 / 122 |

FFprobe confirmed the requested dimensions, nominal FPS and equal video-stream
durations. The ManimGX ports changed the import and calibrated the closing
hold by preset. ManimGX emitted fewer frames during holds and the HTML ports
use approximate equivalents for some animations. These wall times describe
the measured pipelines with those settings.

Each HTML pair had identical decoded frames. The two runs also measured the
expected browser resource blocks and offline grading, an opaque exercise
origin, blocked storage and parent access, and empty scores after reload.
An earlier screenshot-scaling run showed inconsistent equation pixels, which
the fixed raster density resolved in this Windows sample.

Raw local reports and MP4s are under `.cache/h2-task12-fixed-density/`.
The earlier [different-duration GX measurements](gx-benchmark-windows-2026-12-26.md)
remain historical evidence.
