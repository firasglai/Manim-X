# Fractions — dark grid reference analysis

Source: `2_Comparer des fractions_1.mp4`, 205.000 s, 1920 × 1080,
30 fps. Source hash and stream metadata: `evidence/source.json`.
Evidence: 69 chronological samples at 3-second spacing, 12 full-resolution
frames and three 0.25-second transition strips. Audio was not transcribed,
uploaded or used as part of this visual preset.

## Background

The background is not solid black. It is a near-black square grid, about
136 pixels between principal lines at 1080p, fading heavily toward the edges.
There is no chalk dust, paper grain or decorative constellation layer.
`background.png` is the decoded empty opening frame, unchanged. Its pixels
therefore retain the original grid, vignette and compression characteristics.
The source grid shifts subtly over time: the still is not an exact animated
background clone. Do not add a camera zoom to the foreground to mimic this.

## Typography

- Title at 4 s: Times New Roman Bold is the strongest tested candidate. Normalized
  binary-mask IoU is **0.8589**, compared with 0.4346 for Times New Roman Regular.
  Ink rectangle: **[209, 476, 1708, 610]** pixels (top-left/bottom-right).
- The large `5` at 12 s matches **Times New Roman Regular** at **0.9278**,
  versus 0.4667 for Times New Roman Italic. Do not italicize the digits.
  Its ink is 123 × 215 pixels. Algebraic letter styling is a visual inference,
  not covered by that numeral measurement.
- White numerals and headings have a narrow dark edge/shadow. Fractions use
  thin white horizontal bars, with numerator and denominator independently
  colored and animated. The source is not evidence of the use of MathTex.
- There is no modern sans-serif body system or permanently visible header.

The scores compare normalized masks, allowing independent width/height fitting;
they are not percentages of full-frame similarity. Rendering, tracking, shadow,
hinting and compression still differ. Installed fonts are inventoried and
hashed in `render-recipe.json`, not redistributed. An engine must not silently
substitute its default equation font.

## Color and teaching roles

Exact decoded interior pixel modes (not guessed original RGB settings):

| Role | Color | Evidence |
|---|---|---|
| Main text / fraction bars | `#FFFFFF` | 4 s title |
| Introductory comparison / attention | `#FFE800` | 12 s relation |
| Highlighted denominator / conclusion relation | `#FE0000` | 36 s denominators |
| Multiplication factors and arrows | `#2E7FEC` | 84 s factors |
| Established common denominator | `#37FD13` | 132 s denominators |

The same color can have a different local role in a later example: 180–204 s
uses yellow denominators and a red relation. Assign colors per comparison,
then keep the assignment stable; do not force a universal “red means error”.
Background/guide scalar colors are approximate fallbacks; the actual PNG is
authoritative. Sampling masks and crops are in `evidence/measurements.json`.

## Layout and temporal grammar

| Source interval | Observed visual pattern |
|---|---|
| 0–6 s | Centered bold title, progressive left-to-right reveal, readable hold, fade |
| 9–21 s | Very large 5 and 7; yellow relation; group shrinks/moves left for another example |
| 24–30 s | Algebraic fraction; denominator highlight; comparison arrow |
| 30–49 s | Two large fractions, red denominators, smaller numerator comparison below |
| 51–64 s | Symbolic pair; stepwise blue/yellow multiplication factors |
| 66–81 s | Numerical pair plus a smaller right-side factorization table |
| 84–114 s | Two stacked transformation rows; blue factors; green resulting denominators |
| 117–139 s | Compared results; relation appears; originals return without resetting the lesson |
| 141–177 s | Equality question, worked conversion, green rectangular comparison emphasis |
| 180–205 s | Yellow denominators; blue opposing arrows; final red relation and explanation |

The opening settles by approximately 0.75 s at quarter-second sampling.
Around 9–10 s the numerals grow/reveal into place, rather than everything
appearing in a static slide. Several later reading holds last many seconds.
The package's 0.65 s reveal, 0.5 s transition and 2 s minimum reading hold are
inferred defaults, not recovered keyframes or fixed narration durations.

## Fidelity and handoff

`title-calibration.png` newly typesets the source title using the candidate font
and measured ink box, over the opening background. `example.png` uses new
fraction content. Both are Pillow calibration images, not Manim renders.
Do not use reference-frame foreground pixels as editable scene content.

The reusable package is authored. Project selection, asset copying, native font
calibration, animated grid reproduction and generated-scene render comparison
are not implemented here. It would be incorrect to call it a proven exact clone.
