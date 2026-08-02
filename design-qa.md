# Design QA — studio workflow layout

**Source visual truth**

- `design-qa/reference-edit.png` — 1657 x 903 px.
- `design-qa/reference-code-list.png` — 1908 x 906 px.
- `design-qa/reference-settings.png` — 1912 x 912 px.
- `design-qa/reference-code-detail.png` — 1916 x 910 px.

**Implementation evidence**

- `design-qa/implementation-edit-v2.png`
- `design-qa/implementation-code-list.png`
- `design-qa/implementation-settings.png`
- `design-qa/implementation-code-detail.png`
- Combined comparisons: `design-qa/comparison-edit-v2.png`, `design-qa/comparison-all.png`, and `design-qa/comparison-code-detail.png`.

**Viewport and normalization**

- Browser-rendered implementation viewport: 1600 x 900 CSS px, device scale factor 1.
- Implementation screenshots: 1600 x 900 px.
- Source screenshots were normalized with `object-fit: contain` into equal 1:1 comparison slots; no cropping was used.
- State: dark desktop workspace; Edit empty state, Code list, Code detail for Energy equation, and Settings defaults.

**Full-view comparison evidence**

- `comparison-all.png` confirms the shared project sidebar, three-part tab bar, split workbench/preview composition, three-scene timeline, and bottom project actions across the reference and implementation.
- `comparison-edit-v2.png` provides a clean equal-slot comparison of the Edit composition after the preview-ratio fix.

**Focused region comparison evidence**

- `comparison-code-detail.png` compares the dense Monaco editor, toolbar, rendered-class row, preview, timeline, and project bar at readable scale.
- The Settings and scene-list regions are readable in `comparison-all.png`; no additional crop was required.

**Required fidelity surfaces**

- Fonts and typography: system UI typography matches the reference's compact desktop character; Monaco preserves Python-specific monospaced syntax styling. Weights and truncation remain readable at 1600 x 900.
- Spacing and layout rhythm: the 236 px sidebar, three-column tab control, split workspace, 132 px timeline, and centered project bar preserve the reference hierarchy without viewport overflow.
- Colors and visual tokens: near-black surfaces, neutral gray cards, teal active/focus treatment, yellow edit state, red destructive state, and white primary content track the reference palette.
- Image quality and asset fidelity: the design contains no photographic or illustrative assets. Existing Lucide icons remain sharp vector library assets; the preview contains editable equation content, not a raster placeholder.
- Copy and content: all requested controls are present. Labels explicitly mark token usage and AI/provider behavior as illustrative or local so the UI does not claim unavailable capabilities.

**Comparison history**

1. Pass 1 — blocked: the preview canvas collapsed to a 14 px strip because the preview and settings ratio classes shared a height rule. Evidence: `design-qa/implementation-edit-v1.png`.
2. Fix: added explicit preview width/height resets for 16:9, 9:16, and 1:1 canvases.
3. Pass 2 — passed: the preview now renders at the intended aspect ratio and no actionable P0, P1, or P2 mismatch remains. Evidence: `design-qa/implementation-edit-v2.png` and `design-qa/comparison-edit-v2.png`.

**Primary interactions tested**

- Edit, Code, and Settings tab navigation.
- Local prompt submission and honest unconnected-AI response state.
- Scene-list selection into the Monaco code detail.
- 9:16 aspect-ratio selection, duration change to 90 seconds, fast model selection, and local rules save.
- Console checked after interaction: no warnings or errors.

**Intentional constraints / follow-up polish**

- Public sharing, support chat, token purchase, real generation, unrestricted imports, scene deletion, local persistence, rendering, and MP4 export are omitted or disabled because they are outside this increment or PRD non-goals.
- The implementation keeps the project sidebar visible in Edit because the other reference states establish it as persistent workspace navigation.

**Final result**

final result: passed
