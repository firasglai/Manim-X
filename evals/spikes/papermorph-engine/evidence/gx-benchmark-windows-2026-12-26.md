# H2 task 1.2 — Windows ManimGX comparison

Windows 11 build 26300, AMD64; pinned ManimGX 0.1.1. Both H0 corpus scenes
used the original CE source with only the import changed to `manimgx`.
`benchmark_gx.py` timed two separate CLI invocations per scene and preset,
including startup and encoding. FFprobe read H.264 and the requested stream
dimensions and nominal frame rate for all eight MP4s.

| Scene | GX 854×480 / 15 FPS | GX 1920×1080 / 30 FPS | Historical H0 HTML preview | Historical H0 HTML final |
|---|---:|---:|---:|---:|
| `equation_reveal` | 7.423, 2.809 s | 3.987, 4.143 s | 9.7–10.4 s | 51–55 s |
| `circle_transformation` | 2.891, 2.486 s | 3.558, 3.753 s | 5.7–5.8 s | 30–31 s |

GX video-stream durations were 7.067/7.033 s for the equation and 5.600/5.533 s
for the circle (preview/final). The historical HTML runs used the ports, with
durations of 8.6 s and 5.2 s, so these are scene wall times, not an equal-frame,
same-session speed ratio. This does not establish exact frame cadence or product
acceptance. The full local report is at `.cache/h2-gx-windows/gx-benchmark.json`.
Native macOS containment, determinism and exercise measurements remain open.
