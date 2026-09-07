# 0024: Project soundtrack and sequence layout

Date: 2026-08-20

Status: Implemented locally; native acceptance pending

Affected requirements: FR-001, FR-013, FR-040–045, FR-094–095, FR-108–118, SEQ-01–08, EX-04, EX-07–08, NFR-07; Decision 0014.

## Context

Phase 6 concatenates ordered scene videos as a silent MP4 (`EX-04`). Educators often already have one voice-over for the whole lesson. Overlaying that file on an unfitted concat drifts as soon as any scene renders short or long. Decision 0014 hid `TimelinePanel` in the Academia edit shell, leaving no whole-project audition surface. MVP non-goals still exclude a general NLE, multi-track editing, voice-over generation and subtitles.

## Decision

- The soundtrack is the clock: one copied file under `assets/audio/`, one offset, absolute scene slots. Duration is extracted locally with the existing bounded ffprobe path. Transcription is out of scope.
- Sequence layout is a dedicated project page, the same presentation pattern as Templates. The concatenated player uses the full width remaining beside the main sidebar. Cut, Fade and Crossfade are chosen by clicking a gutter between scene blocks. There is no side inspector for transition type.
- Sequence Play reuses retained 854 × 480, 15 FPS scene previews. Render preview is a bounded 480p/15 FFmpeg stitch so fades can be judged. Export remains the existing 720p or 1080p final path, then applies the same joins and muxes the same file.
- Fade and Crossfade are duration-neutral: they steal 0.25–0.5 seconds from the end of A and the start of B. The voice-over is never split or crossfaded. Short clips hold the last frame to the next slot; overruns block that scene. Playback-rate stretching is forbidden.
- Compact Play and Trash live on the project folder row. Play opens the sequence page. Trash confirms removal from Studio recents or moving the project folder to the operating-system trash. Draft-task `.trash/tasks` paths are unchanged. Scene-owned files use the operating-system trash (Decision 0025).
- Decision 0014 remains in force for the chat shell: do not restore `TimelinePanel` under AI Chat. FR-095 is amended so the sequence page is the whole-project player. Selecting a scene chat leaves that page and restores scene Preview.

## Consequences

- Phase 6 silent export stays implemented and valid when no soundtrack is attached and every join is Cut.
- The edit shell stays chat-centric. Whole-project timing work happens only on the sequence page.
- Implementation must go React → approved Tauri commands → local Python agent → isolated FFmpeg. Frontend paths are not retained after native soundtrack selection. Scene code still never runs in the persistent agent.
- Native-acceptance work already open for Phases 6 and 7 is not blocked by this specification.
