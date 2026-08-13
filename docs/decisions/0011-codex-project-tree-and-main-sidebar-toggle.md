# Decision 0011: Codex-style project tree and main-sidebar toggle

Date: 2026-08-10  
Status: Accepted for local implementation; native desktop acceptance pending

## Context

Decision 0010 introduced a bounded HTML project selector in the persistent application sidebar and grouped scene-task histories in a second rail visible only inside AI Chat. The result split one navigation concept across two controls and did not match the requested Codex-style project tree. Preview already owns `Ctrl+T`, so the complete main sidebar needs a separate shortcut.

## Decision

- Replace the HTML project selector and separate AI Chat history rail with one persistent main-sidebar tree.
- Represent every bounded active/recent project as a collapsible row. A collapsed row uses the closed-folder icon and an expanded row uses the open-folder icon.
- The expanded active project lists New scene chat, one row per scene with its newest associated task state and history count, unmaterialized draft tasks and the optional read-only legacy planning entry.
- Expanding an inactive recent project opens it through the existing bounded project-open command. The newly active snapshot replaces scenes and tasks; the frontend does not enumerate arbitrary paths or retain merged cross-project task state.
- Selecting a scene row uses the existing `selectScene` path before opening its latest task. Preview identity, local time and the global project playhead therefore synchronize through existing stores, while the whole-project timeline remains mounted.
- Add an always-reachable toolbar toggle and `Ctrl+B` for the complete main sidebar. Keep `Ctrl+T` exclusively for Preview.

## Consequences

- Project, scene and chat navigation now has one hierarchy and remains visible in AI Chat, Code and Settings when the sidebar is open.
- One scene row represents its scene conversation and opens the newest associated task; the displayed count preserves awareness of older immutable task manifests without merging them.
- The tree continues to use application-known active/recent paths and existing approved commands, so the React to Tauri to local-agent to isolated-Manim architecture boundary is unchanged.
- Native acceptance must verify keyboard focus, folder icon changes, project replacement and shared scene/timeline selection in the rebuilt desktop executable.

## Affected requirements

FR-080, FR-082, FR-092, FR-094, FR-095; NFR-02, NFR-03, NFR-05, NFR-08; Phase 7.6. This record supersedes only the navigation-layout portion of Decision 0010; its task-owned model/effort decision remains unchanged.
