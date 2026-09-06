# 0014: Minimal shell hides Timeline and ProjectBar

Date: 2026-08-12

## Context

The approved screenshot-driven Academia Studio layout replaces the existing dense workspace with a minimal three-panel shell: project and scene navigation on the left, AI Chat in the center, and Preview plus Manim code on the right. The requested composition explicitly removes the visible Timeline and bottom workspace gadget.

FR-095 currently states that the whole-project timeline remains present while scene-history selection restores scene-local Preview and playhead state. Hiding the Timeline is therefore an intentional presentation-level deviation until the PRD is amended or the panel is restored. [Decision 0024](0024-project-soundtrack-and-sequence-layout.md) is that amendment: the whole-project player is the sequence page, not a restored edit-shell `TimelinePanel`.

## Decision

- Do not render `TimelinePanel` or `ProjectBar` in the Academia Studio shell.
- Retain their underlying playback, playhead, export, save, and selection state contracts.
- Keep scene selection authoritative: selecting a scene chat updates the shared selection, Preview state, playhead, and Manim code together.
- Expose project parameters, save, export, and final-video actions through the Parameters modal.
- Keep the removed component locations as explicit JSX comments so the presentation can be restored without deleting the underlying implementation.

## Consequences

- The requested minimal shell matches the supplied visual reference and avoids duplicate workspace controls.
- Timeline scrubbing, visible whole-project sequencing, and bottom-bar actions are unavailable from the primary shell while this decision is active.
- Automated scene/playback state remains covered. FR-095 is amended by Decision 0024: the sequence page is the specified whole-project player; this decision still hides `TimelinePanel` in the Academia edit shell.

## Affected requirements

- FR-080
- FR-081
- FR-082
- FR-092
- FR-093
- FR-094
- FR-095
- NFR-02
- NFR-05
- NFR-08
