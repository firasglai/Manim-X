# Matter — light graph-paper reference analysis

Source: `2_Les changements d_état de la matière.mp4`, 170.200 s,
1920 × 1080, **25 fps**. Source hash and stream metadata are stored locally.
Evidence: 57 chronological samples at 3-second spacing, 13 full-resolution
frames and three 0.25-second transition strips. No remote video analysis,
audio transcription or model call was used.

## Background

The background is off-white graph paper with gray lines, approximately
53 pixels apart at 1080p. The lines have softness and small irregularities;
it is not a bright white canvas or a new CSS grid. The grid changes subtly
over time. `background.png` preserves the opening texture as a still.

The opening frame contains a tiny foreground tip near (488, 610). Only the
22 × 36 pixel box [478, 593, 500, 629] was replaced with the graph-paper patch
[478, 540, 500, 576], one grid period above it. The untouched frame is retained
in evidence. No image generation or whole-frame background reconstruction was
used. This local cleanup and the frozen grid are explicit fidelity limits.

## Fonts and effects

- Times New Roman Bold is the strongest tested title candidate: normalized mask
  IoU **0.7976**, compared with 0.4373 for Times New Roman Regular. Source title
  at 4 s has ink rectangle **[496, 474, 1420, 581]** pixels.
- Headings and important process names are bold serif. Connective explanatory
  text and some state labels use a lighter serif. The source does not make every
  body label bold; use role-specific weights.
- Colored headings have a broad, faint same-color halo; photos and illustrations
  have soft gray or colored shadows. The 13 px glow radius and 0.5 opacity in
  the recipe are visual starting estimates, not extracted effect settings.
- The final small process infographic contains its own sans-serif labels. These
  are embedded illustration content, not the main video typography contract.

Font metadata is not recoverable from this encoded video. The tested installed
font binaries are inventoried, not bundled. Side-by-side specimens are retained.
Mask scores normalize width and height and do not establish pixel equivalence.

## Palette

Measured decoded interior modes (sampling crops: `evidence/measurements.json`):

| Role | Color | Frame |
|---|---|---|
| Purple title | `#3714F6` | 4 s |
| Orange process heading | `#F06104` | 76 s |
| Red process label | `#ED2220` | 60 s |
| Blue introductory heading | `#428AF9` | 20 s |
| Yellow Solidification label | `#FCFF42` | 44 s |
| Green process heading | `#0BA43C` | 100 s |
| Pink Transitions heading | `#EE2069` | 12 s |
| Cyan relation arrow | `#2AD0FA` | 102 s |

The scalar background, black ink and guide fallbacks are approximate; the PNG
is authoritative for the background. These are decoded swatches, not recovered
original authoring settings. Compression, halo and display transfer matter.

Process-label observations: Fusion orange; Solidification yellow; Sublimation
red; Évaporation blue; Condensation orange; Liquéfaction purple; Condensations
solides green. Arrows are often bright cyan, sometimes red. Colors identify
the local concept; they do not universally mean success or failure. The closing
infographic has its own color assignments.

## Layout and motion

| Source interval | Observed visual pattern |
|---|---|
| 0–3 s | Two-line black serif opening; staggered character reveal; crossfade |
| 3–11 s | Purple title moves to upper area; centered ice illustration and small supporting icons |
| 12–18 s | Pink “Transitions” above a blue/purple explanatory line |
| 19–27 s | Blue title, three illustrated states and captions in a horizontal arrangement |
| 27–33 s | New two-line section heading, then a centered process term |
| 33–49 s | Ice/melt illustration; rounded glass-of-water photo; colored label overlaps example |
| 51–61 s | Large state-to-state equation with red arrow; rounded dry-ice/mountain examples |
| 63–85 s | Blue/orange process titles; cyan arrows; boiling-water and condensation panels |
| 87–104 s | Purple/green process headings, illustrated particle panel and cyan relation arrow |
| 105–113 s | Black explanatory sentences with selected words colored purple/orange |
| 114–125 s | Three soft teal/blue illustrations with broad whitespace |
| 126–148 s | Two blue containers framing a centered multiline black statement |
| 150–170 s | Small multi-process infographic grows and accumulates labels |

At 26–26.5 s, the illustration row fades while the title persists. At
27–27.75 s the next heading reveals in staggered characters. This is a
continuity pattern; do not replace it with unrelated slide transitions.
Photo panels are roughly 34–59% of frame width depending on the example,
with round corners around 20–45 px and soft shadows (visual estimates).
Labels may sit above, below or over the picture, as the references show.

## Fidelity and reuse

The background asset, font candidate, effect treatment, geometry and examples
are reusable. The mountain, glass, kettle, illustrations and closing infographic
are lesson-specific content. They are retained only inside evidence frames,
not falsely packaged as clean source illustrations or transparent assets.
New lessons need appropriate approved illustrations to reproduce this treatment.

`title-calibration.png` and `example.png` are newly typeset Pillow images, not
native Manim outputs. Engine metric/effect calibration, animated grid matching
and a native generated-scene comparison remain required for an exact-clone claim.
The 25 fps source does not change the app's permitted export frame rates.
