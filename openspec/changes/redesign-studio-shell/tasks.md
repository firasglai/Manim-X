# Tasks

Work starts only after the owner approves the proposal.

Rust host, Python agent and schemas: **no tasks**. If a step seems to need one, stop and ask. `tauri.conf.json` is changed only if the owner approves the new minimum window size.

Each step ends with `pnpm lint`, `pnpm typecheck` and the affected Vitest files, plus screenshots in Light and Dark shown to the owner **before the next step starts**.

## 1. Frontend: tokens, themes and fonts

- [x] 1.1 Record a baseline: `pnpm check` results and screenshots of the current screens.
- [x] 1.2 Add `tokens.css` with the `chrome` and `editor` groups and the `data-surface` mapping; test every text and focus pair against 4.5:1 and 3:1.
- [x] 1.3 Replace `useSettingsTheme` with the app-wide theme store; test saved, missing, unknown and unreadable values, System changes, and that a theme change does not remount the workspace.
- [x] 1.4 Add the blocking `theme-boot.js` and token stylesheet link; test that it agrees with the store for every input and that `tauri.conf.json`'s CSP is unchanged.
- [x] 1.5 Bundle Schibsted Grotesk and Inter with licences, source and hashes; update `NOTICE`; check French accents and Greek offline.
- [x] 1.6 Give popovers, menus, selects, tooltips, dialogs, toasts and Monaco the right surface and theme.
- [x] 1.7 Offer Light, Dark and System in Settings > Appearance and correct its description.
- [x] 1.8 Replace the mixed Studio look with one Light/Dark switch in the sidebar and rail (owner, 2026-12-28).

## 2. Frontend: sidebar

- [x] 2.1 Add the `StudioLogo` text placeholder as its own component.
- [x] 2.2 Add `buildSidebarTree` and test order, engine badges, every status, drafts and an empty project list.
- [x] 2.3 Rebuild `ProjectSidebar` with Search, New project, All projects, tree and Settings; keep the hooks used by `tests/desktop/project-plan.spec.mjs`.
- [x] 2.4 Add the row "..." menus; test pointer and keyboard use, confirmations and the disabled draft case.
- [x] 2.5 Add the 40px rail and focus handling; keep Ctrl/Cmd+B.
- [x] 2.6 Test search over projects, scenes and drafts, no match, and restoring the expanded state.

## 3. Frontend: home and chat input

- [x] 3.1 Move the unsent prompt to a small store so it survives a remount; test that prompts do not leak between chats and that request assertions pass unmodified.
- [x] 3.2 Rebuild the input layout, + panel, Models selector with effort, chips and Send states.
- [x] 3.3 Build the home screen for no project, empty scene chat and empty Project plan; dock the input once there is content.
- [x] 3.4 Keep the prompt while the user creates or opens a project; test success, each cancel point, failure and a project with existing chats.
- [x] 3.5 Restyle the conversation, interview, plan review, diff review, status cards and suggestions.
- [x] 3.6 Restyle the Preview column, final video, code panel and code workspace.
- [x] 3.7 Restyle the live HTML preview and layout findings; `src/security/` tests pass unmodified.

## 4. Frontend: editor and right panel

- [x] 4.1 Rearrange `SequenceWorkspace` into top bar, canvas, transport and timeline without changing its state or pointer logic.
- [x] 4.2 Size the canvas from the project aspect ratio; test 16:9, 9:16 and 1:1.
- [x] 4.3 Restyle timeline, transitions, soundtrack and waveform; redraw the waveform on theme change.
- [x] 4.4 Collapse the sidebar on entry and restore it on exit.
- [x] 4.5 Add the Styles panel for no plan, working plan, plan awaiting approval and approved plan with Apply; test errors.
- [x] 4.6 Test that no editor action starts an AI task, and that going back restores the previous chat, Preview and unsent prompt.

## 5. Frontend: remaining screens

- [x] 5.1 Settings, all sections and footer actions.
- [x] 5.2 Create scene, ask, delete and project dialogs, with focus trapped and returned.
- [x] 5.3 Runtime setup gate, licence gate and banner, update banner.
- [x] 5.4 Render errors, HTML diagnostics, export and sequence progress, toasts.
- [x] 5.5 Remove `--academia-*`, unused rules and remaining hex colours; add the test that keeps hex colours inside `tokens.css`.

## 6. Acceptance and docs

- [ ] 6.1 Check every row of the action table in proposal.md; record how each was checked.
- [ ] 6.2 Check Light and Dark at 1024x680 and 1440x900 (and 980x660 if it is still allowed), sidebar expanded and collapsed, with a 16:9 and a 9:16 project; check for clipped content.
- [ ] 6.3 Check keyboard-only use, focus return, accessible names and reduced motion.
- [ ] 6.4 Run `pnpm desktop` and check the main flows in the real app, including startup flash; state what could not be checked.
- [ ] 6.5 With the repository `.venv` on PATH, run `pnpm check` and `pnpm build`; run `openspec validate redesign-studio-shell --strict --no-interactive`.
- [ ] 6.6 Update PRD 8.8 and 9, FR-082, FR-092 to FR-095, FR-113 and FR-120; add FR-130 to FR-132 and NFR-12; update Decision 0068, `docs/architecture.md` and LikeC4, and validate LikeC4.
- [ ] 6.7 Update `docs/implementation-ledger.md` with actual results, each changed test and its reason, and anything not verified.
