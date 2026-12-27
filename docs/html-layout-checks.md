# HTML layout checks and bounded repairs

Scope: H4 `add-layout-probe`; RE-13, FR-073/074/085/086/097/107, EX-01 and
NFR-07–10; Decision 0064.

The isolated HTML render worker measures declared semantic objects and groups
and writes `logs/render-jobs/<jobId>/layout-report.json`. The report records the
source, approved scene specification, runtime, policy, style and viewport
identities. Coordinates are normalized to the stage, with x increasing to the
right and y increasing upward. Coordinates outside 0..1 preserve overflow.

## Thresholds: `html-layout-1`

Every report stores these thresholds. All layout findings are advisory.

| Finding | Reported when |
|---|---|
| `HTML_LAYOUT_SAFE_FRAME` | A visible object extends more than 1 pixel beyond the safe frame, measured at the report viewport. The frozen style supplies the safe margins; the full frame is used when no margins are available. |
| `HTML_LAYOUT_WRONG_AREA` | A visible object extends more than 1 pixel beyond its assigned area, measured at the report viewport. The first approved area listing the object supplies its placement bounds. |
| `HTML_LAYOUT_OVERLAP` | The intersection of two visible objects exceeds 1% of the area of the smaller bounding box. |
| `HTML_LAYOUT_SMALL_TEXT` | Visible SVG text is smaller than 24 pixels when scaled to a 1080-pixel-tall viewport. |
| `HTML_LAYOUT_FOCUS` | More focal objects are visible than the frozen style permits. The default is one; an approved comparison can permit two. |
| `HTML_LAYOUT_LIFECYCLE` | An object is still visible after the approved timeline removes it, unless a later action makes it enter again. |

Hidden, transparent and zero-sized objects are excluded from visible collision
checks. A declared group containing its members is exempt from overlap findings,
as are overlaps declared by the approved object's
`specification.intentionalOverlapWith`. Bounding boxes approximate painted
shapes, so a teacher may decide that a reported overlap is acceptable.

## Sampling and incomplete coverage: `html-samples-1`

The probe samples the end of each beat, the start and end of authored actions,
approved phase ends and approved timeline boundaries. It collects at most 128
samples and measures at most 128 declared objects. It records at most 4,096
findings. Times after 600 seconds are not sampled.

`sampled` means the scheduled samples were collected. `partial` means some
evidence is missing and lists one or more reasons:

| Reason | Meaning |
|---|---|
| `missing-registry` | The scene declares no semantic objects or groups, as can happen with manual or older HTML scenes. |
| `missing-approved-spec` | No matching approved scene specification was available. |
| `unmapped-object` | A visible element has an unknown semantic ID, a declaration is invalid, or authored and approved object IDs differ. |
| `ambiguous-mapping` | A semantic ID is declared or rendered more than once. |
| `unmeasured-object` | An object could not be measured, or the object limit was exceeded. |
| `sample-limit` | Some planned times were not collected, or samples were removed to meet the transport size limit. |
| `probe-unavailable` | Browser measurement failed or produced no samples. |
| `finding-limit` | Some findings were omitted because of the finding or transport size limit. |

Neither coverage state proves that every frame is free of layout problems.
Moments between samples are not checked, and an empty findings list describes
only the recorded observations. Manual scenes without a registry remain
renderable and report partial coverage.

If the host receives a report larger than 256 KiB, it reduces the transported
copy and marks it partial. The stored render report remains unchanged. If the
worker cannot write a valid report, it logs that layout evidence is unavailable
and keeps the successful video.

## Follow-ups and repairs

The host attaches only current layout evidence to HTML code-only follow-ups and
repairs. Evidence for a different source, specification, style, runtime or
policy is not reused. When no current report is available, a selected-object
follow-up tells the model that measurements are unavailable.

The model receives at most 12,000 bytes of layout context, with at most six
samples, sixteen measurements and twelve findings. Selected objects and nearby
times take priority. The context records how many measurements and findings were
omitted. A selected time between samples is matched to the nearest measurement,
which retains its actual sample time.

Each requested HTML run permits at most two repair attempts, numbered 1 and 2.
The Python agent rejects any other repair attempt number before starting the
model, whether or not layout measurements are available. The Rust host enforces
the same limit and counts only committed repair proposals. A visual repair and
its automatic corrections of rejected source share this limit. Initial
composition and ordinary follow-ups retain the separate pre-proposal correction
limit of two automatic corrections described in Decision 0050.

Layout warnings guide teacher-driven AI chat. A successful render with layout
warnings does not itself start another model call. Render failures retain their
existing repair workflow, and an eligible HTML render repair also receives
current layout evidence. Every repair produces a proposal that the teacher must
review before it replaces accepted source.

After two repairs, no further automatic repair starts for that run. The teacher
can submit as many later follow-up prompts as needed; each new teacher prompt
starts a new run with its own repair allowance.

Unresolved visual warnings leave the accepted source, successful video and
layout report intact, and Export remains available. Code-policy violations and
failed renders remain blocking and preserve the previous accepted source and
last successful preview according to the existing workflow. Manim layout
diagnostics remain advisory and do not gain an HTML layout repair loop.
