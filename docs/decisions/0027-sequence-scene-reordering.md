# 0027: Scene reordering by drag on the Sequence timeline

Date: 2026-09-07

Status: Implemented; native acceptance pending

Affected requirements: FR-113, FR-114, FR-119, FR-125, SEQ-01, SEQ-02, SEQ-12, SEQ-13; extends Decision 0026. Decisions 0014 and 0024 remain in force.

## Context

Decision 0026 called the scene row a "locked video track" and SEQ-12 recorded reordering as out of that increment's scope, which was a presentation and interaction correction only. Reviewing the shipped page against the client's actual workflow, the picture order is the one property the timeline shows but does not let the user change: the order is fixed at generation time and the only spatial control on a block is `slotStartSeconds`, which moves a slot in absolute time and cannot express "this scene now plays third instead of first".

The plumbing for the change already existed and was unused. `reorder_scenes` is a registered Tauri command backed by `ProjectManager::reorder`, which rejects any list that is not an exact permutation of `scene_order`, renumbers `scene.order` through `normalize_order`, and persists. `reorderScenes` was already bound in `services/tauriCommands.ts`. No frontend called either.

## Decision

- **Scene blocks reorder by dragging the block body along the video track.** The drop position is decided by the pointer against block midpoints, so the gesture reads the way it does in every editing tool the client already uses.
- **Drag and seek share one press.** A press that never travels `REORDER_THRESHOLD_PX` (4 px) stays the existing seek click; past the threshold it becomes a reorder and the seek is suppressed on release. This keeps FR-113's click-to-seek intact rather than trading it away for the new gesture.
- **The frontend submits a full id permutation, never an index delta.** `onReorderScenes` hands `reorder_scenes` the complete new order, which is exactly the contract `ProjectManager::reorder` validates. The frontend continues to pass IDs only.
- **A reorder re-pins explicit slot starts sequentially when any exist.** `slotStartSeconds` is an absolute sequence time, so a reorder on its own would leave pinned scenes sitting at their old positions and contradict the order just dropped. When any scene carries a pin, `App.tsx` re-pins every scene in the new order at packed starts. Projects with no pins re-pack for free through `buildSequenceLayout`'s cursor.
- **No new Tauri command, agent message, schema field or FFmpeg argument.** This increment consumes the existing `reorder_scenes` contract.
- **Scope stays narrow.** Reordering is the only capability added. Per-scene audio, extra audio lanes, clip trimming, gain envelopes and third-party editor SDKs remain non-goals, and SEQ-12 continues to hold for everything except the reordering sentence this decision replaces.

## Consequences

- SEQ-12's "locked video track" now means the track carries one lane and no trimming; it no longer means the order is immutable. FR-114 and FR-125 read together.
- Transition assignments follow the scene they belong to, since `transitionOut` is a scene field and blocks are rebuilt from the new order. The last scene's transition is normalized to `cut` by `buildSequenceLayout` as before.
- Encoded output is unchanged for a given order: EX-04, EX-07, EX-08, SEQ-05 and SEQ-07 semantics are untouched, and a reorder changes the picture sequence exactly as a manual order change always would.
- Architecture boundary unchanged: React → approved Tauri commands → local Python agent → isolated FFmpeg. Rust remains the owner of `scene_order` and rejects any non-permutation.

## Review findings from Increment 8.3 corrected alongside this change

Five defects found reviewing the shipped 8.3 page, all fixed in this increment:

1. **Playhead misaligned from the tracks by 14 px.** `.sequence-timeline-scroll` carried `padding: 8px 14px 14px`. Blocks and ruler ticks are laid out in the content box while the absolutely-positioned playhead measures from the padding box, so the two disagreed by the inline padding — the exact property FR-119 exists to guarantee. Horizontal padding moved to `.sequence-timeline`.
2. **Ctrl+wheel zoom could not preventDefault.** React attaches `onWheel` passively at the root, where `preventDefault()` is a no-op, so the browser page zoom was never suppressed. Replaced with a native `{ passive: false }` listener on the timeline container.
3. **Join menu rendered inside the horizontally scrolling timeline**, so it scrolled with the tracks and fought the scroll container's height. Moved to the toolbar row.
4. **Volume was not re-applied when the stage swapped media elements** between the live player, the rendered stitch and the export player. The effect now also depends on the stage's source identity.
5. **Ruler tick generation was unbounded**; a long project at maximum zoom would build tens of thousands of nodes. Minor ticks are dropped past `MAX_TICKS` (1500).
