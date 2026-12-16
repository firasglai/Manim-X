# 0051: Sequence playback uses one prepared video and one transport

Date: 2026-11-19

Status: implemented; browser/native playback acceptance pending.

Requirements: FR-112, FR-113, FR-115, FR-117, FR-120, EX-08, SEQ-03/04/07.

## Decision

Opening Sequence immediately prepares its retained-preview 480p stitch if none exists, including cut-only sequences. The project-row Play action carries a playback request into the workspace, including subsequent clicks while the workspace is already open. Once preparation and video metadata loading finish, that request starts playback. No Manim scene is re-rendered for this action.

Changing a transition waits for the bounded save command, commits snapshot invalidation, then requests a new stitch. The updated preview remains paused. The stage uses the existing shadcn Card primitives and theme to show progress during preparation and video loading, without Cancel. Global job cancellation outside the sequence workspace is preserved. Failed preparation/loading exposes Retry preview, without automatic retry loops.

Preview and final export both use the same native video element implementation and the existing timeline transport. Stage videos have no native media controls. The stitch contains the soundtrack, so there is no separate playing audio element or animation-frame playback clock.

Transport intent controls play/pause. Media time updates only update the displayed playhead; only explicit seek gestures write currentTime. Metadata loading applies the retained seek target. The player ignores old interrupted play failures and pauses detached media when late play promises settle. Cleanup pauses media on source change and unmount. Snapshot updates invalidate the stitch; stale host results are discarded. URLs use job identity rather than elapsed render time.

## Reason

Independent file swapping could not audition encoded transitions. Connecting the video and timeline with bidirectional play/pause and seeking created media-event feedback, while opening the sidebar player carried no playback intent. A single prepared stream and one-directional transport commands address those integration problems. This supersedes the earlier immediate cut-only audition and explicit-Play-to-prepare behavior.

ManimGX FadeIn/FadeOut animate mobjects inside scenes. They do not repair playback coordination across independent MP4s. Native scene authoring and engine-independent editor joins remain separate.

## Verification boundary

Component tests exercise sidebar entry through the real sidebar and workspace, metadata handoff, pause/resume and delayed play promises, unmount cleanup, failed loading, transition save ordering, progress and shared seeking/volume. Media APIs and Tauri URL conversion are mocked. Earlier real FFmpeg frame tests cover encoded joins. A real-video browser harness was prepared, but browser access reported that its host was unavailable. No live WebView or user-project playback acceptance is claimed.
