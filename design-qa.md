# Design QA - Academia Studio minimal shell

## Source visual truth

- `C:/Users/Firas/AppData/Local/Temp/codex-clipboard-93e77333-2200-4743-96b1-291a42801efa.png` - 1892 x 897 px.
- Requested product additions: expandable project folders and scene chats, synchronized scene Preview and Manim code, LaTeX attachment, brain-icon model control, energy-icon effort control, and a Parameters modal in place of sign-in.

## Implementation evidence

- `design-qa/implementation-academia-v2.png` - final browser capture.
- `design-qa/comparison-academia-v2.png` - equal-size source/implementation comparison.
- `design-qa/implementation-parameters.png` - Parameters modal and retained project controls.

## Viewport and state

- Source viewport: 1892 x 897 px.
- Browser viewport: 1892 x 898 CSS px at device scale factor 1; the comparison crops the extra bottom pixel for a 1:1 frame.
- State: sample project expanded, Energy equation selected, AI Chat empty state visible, Preview open, and Manim code visible.
- Measured implementation geometry: 280 px sidebar; center panel starts at x=287 and is about 806 px wide; output panel starts at x=1100 and is about 792 px wide; composer is about 780 x 145 px at x=300, y=741.

## Fidelity review

- Layout: the three-panel composition, borders, dark surfaces, header heights, large empty chat canvas, centered prompt suggestions, right-side Preview/code split, and bottom composer track the reference closely.
- Navigation: project folders retain open/closed states, scene rows remain compact, and the selected scene is highlighted.
- Chat controls: LaTeX attachment, model, effort, and send controls stay inside the composer without recreating the removed workspace gadget.
- Preview and code: scene selection uses the existing bounded selection path and updates Preview, global playhead state, and Monaco code together; a short loading veil prevents stale content during switching.
- Parameters: the bottom-left control opens a modal containing the retained settings, save, export, and final-video actions. No sign-in control is present.
- Quality: no actionable P0, P1, or P2 visual mismatch remains. The browser fallback title substitutes for a rendered MP4 outside Tauri, and the project tree intentionally shows multiple scenes rather than the reference's single video item.

## Comparison history

1. Pass 1: the center/right width ratio, suggestions, composer height, and wordmark did not yet align closely enough. Evidence: `design-qa/implementation-academia-v1.png` and `design-qa/comparison-academia-v1.png`.
2. Fix: matched the source panel proportions, raised the suggestion stack, set the composer to the reference height, refined the wordmark, and tightened output-panel chrome.
3. Pass 2: passed. Evidence: `design-qa/implementation-academia-v2.png` and `design-qa/comparison-academia-v2.png`.

## Primary interactions tested

- Project folder collapse and expansion.
- Scene selection updating the Preview title and Monaco source.
- Sol/Terra model toggle and low/medium/high effort toggle.
- Parameters modal open/close.
- Preview hide/show.
- Console checked after interaction: no warnings or errors.
- Follow-up Preview action QA: the fullscreen control now targets the complete Preview region and swaps to an accessible `Exit fullscreen preview` action while active; the Download action is disabled without media and delegates to the native MP4 save flow when a recorded preview exists. The refreshed browser shell retained the passed layout with no console warnings or errors.

## Intentional deviation

- The visible Timeline and bottom ProjectBar are not rendered, as requested. Their underlying state and actions remain available through scene playback and Parameters. This is recorded in `docs/decisions/0014-minimal-shell-hides-timeline-and-project-bar.md` because FR-095 currently says the whole-project timeline remains present.

## Final result

final result: passed
