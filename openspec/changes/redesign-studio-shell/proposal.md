# Proposal

## Why

The studio shell grew screen by screen. Its colours are 785 hard-coded hex values in `App.css`, layered over an older `--academia-*` palette, and the theme choice in Settings only recolours the Settings window. The owner has approved a new look: a quiet sidebar, a prompt-first home screen, one chat input, and a manual video editor with a light canvas. This change applies that look to the whole app and keeps every existing action.

This change sits **outside both programme ladders** (`OPENSPEC_MANIMGX.md` and `OPENSPEC_HTML.md`). No ladder change blocks it and it unblocks none. It depends on no measured programme fact. Two interactions matter:

- `add-layout-probe` (H4) still has native acceptance open (tasks 4.1, 5.2 and 5.4). That acceptance will run against whichever interface is current. This change restyles the live HTML preview but does not touch its sandbox, messages or security tests.
- `add-chapters-from-tex` (H6) will add chapter, lesson and exercise levels. The sidebar tree is built from nested nodes so those levels can be added, but no empty or fake level is shown now.

## What Changes

- **Theme:** an app-wide choice of Dark (default), Light or System, with a Light/Dark switch in the sidebar, built from two token groups, `chrome` and `editor`. Applied before first paint. A theme the user already saved is respected.
- **Type and shape:** bundled Schibsted Grotesk (chrome) and Inter (editor), one icon stroke width, one accent.
- **Sidebar:** logo, collapse button, search, New project, an All projects tree, Settings. Secondary actions move to a "..." menu. Collapsing leaves a 40px rail instead of removing the sidebar.
- **Home and chat:** "Describe your scene" with a centred input that docks once the conversation has content. Sending without a project asks the user to create or open one and keeps the prompt.
- **Editor:** the sequence page becomes rail, main editor and right panel. The right panel holds "Styles" (the existing presets). Editing is entirely manual: the editor has no chat input and starts no AI task (owner, 2026-12-28). Scenes are created, viewed and changed with AI in the chat screen, beside its Preview.
- **Everything else:** code workspace, planning and diff review, errors, HTML layout warnings, Settings, dialogs, setup and licence gates use the same tokens. `--academia-*` is removed once unused.

No Rust, Python or schema file changes. No new dependency. No change to the CSP.

## Capabilities

### New Capabilities

- `studio-theme`: theme choices, token groups, first paint, contrast and accessibility of the shell.
- `studio-navigation`: sidebar, project tree, search, row menus and the collapsed rail.
- `prompt-home`: home screen, chat input layout, and sending without a project.
- `sequence-editor`: manual editor layout, preview canvas, transport, timeline presentation and Styles panel.

### Modified Capabilities

None. The specs in `openspec/specs/` cover engines, rendering, planning inputs and scene creation, and their behaviour does not change.

## Impact

### PRD identifiers

- Interface sections: 8.8, 9, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7.
- Amended: **FR-082** (Preview column restyled), **FR-092** and **FR-093** (planning options and effort move into the + panel and Models selector), **FR-094** (row actions move into a menu; collapsing leaves a rail), **FR-095** and **FR-113** (the sequence player shares the width with a right panel), **FR-120** (transport layout).
- Kept and re-verified: FR-001, FR-002, FR-004, FR-010, FR-013 to FR-015, FR-020 to FR-025, FR-040, FR-043, FR-044, FR-051, FR-080, FR-081, FR-083, FR-087, FR-107 to FR-112, FR-114 to FR-117, FR-119, FR-121 to FR-126, FR-129, SEQ-02 to SEQ-09, RE-09, RE-13, EX-01, NFR-02, NFR-03, NFR-05, NFR-07, NFR-08.
- Proposed new: **FR-130** (app-wide theme), **FR-131** (sidebar search), **FR-132** (prompt kept while choosing a project), **NFR-12** (keyboard access, contrast, reduced motion, minimum size). These numbers are free today.

### Decisions

New Decision 0068. It amends the presentation parts of 0011 (sidebar), 0014 (Academia shell wording; `TimelinePanel` stays hidden), 0024 (full-width player), 0039-per-role (Settings-only theme) and 0049 (preset picker only in the Project plan). Decision 0039 (retired templates) stays in force.

### Code

Frontend only, under `apps/desktop/src`, plus `apps/desktop/index.html` and font and theme-boot files. `NOTICE` gains the two font licences. `tests/desktop/project-plan.spec.mjs` relies on `aria-label="Open project folder"` and `.project-plan-row`; both are kept.

## Constraints found in the current code

1. **Styles need a Project plan.** `select_project_plan_preset` and `apply_project_plan_preset` only accept a Project plan task that is idle. Without one, the Styles panel cannot save a choice. It shows the current style read-only with a link that opens the Project plan chat. On an approved plan the user still selects, then presses Apply; nothing is applied silently.
2. **Only two presets exist** (Dark grid, Light graph paper). The panel shows two, not the mockup's three.
3. **The minimum window is 980x660** in `tauri.conf.json`, while `App.css` forces the page to at least 1024x680. At the smallest window the app already cuts off 44px on the right and 20px at the bottom. See "Owner decisions".
4. **The preview canvas ignores the aspect ratio today**: a late CSS rule stretches it to fill the panel. The editor canvas will use the project's ratio.
5. **Monaco has one global theme**, so the editable source view and the read-only code panel must share one. Both follow the app theme.

## Colours adjusted for contrast

Measured with the WCAG formula. All other text pairs in the design pass 4.5:1.

| Token | Given | Problem | Proposed |
| --- | --- | --- | --- |
| Editor light, muted text | `#80868d` | 3.61 on bars, 2.97 on canvas, 3.06 on selected tool, 3.29 on clip | `#62686f` (5.54, 4.55, 4.69, 5.04) |
| Focus ring and accent-coloured text on dark | `#843ed0` | 2.84 on raised, 2.43 on selected tool; focus needs 3:1, text needs 4.5:1 | `#b07cf0` on dark surfaces (4.75 or better) |

`#843ed0` with white text stays for Play and active Send (5.86). Light surfaces keep `#843ed0` for focus (4.74 or better).

## Not included: shown in the mockup but not in the app

Left out so there are no dead buttons. Later work:

- Undo and redo in the editor
- The chat input drawn in the editor's right panel; the editor is manual
- Split, trim, markers, delete clip in the timeline toolbar
- Select and hand (pan) tools
- Canvas zoom ("100%" in the top bar); the preview always fits the canvas
- Per-track mute (one volume control exists)
- Cloud icon (the app is local; it would mislead)
- Rename and duplicate scene, and import assets: `CodeWorkspace` has the buttons but `App` never connects them, so users cannot reach them today
- Chapter, lesson and exercise levels in the tree (H6)

## Existing actions that must survive

Checked again at the end of the work (task 6.1).

| Area | Action today | Where it goes |
| --- | --- | --- |
| Sidebar | Create local project | "New project" row |
| Sidebar | Open project folder | Icon button on the "All projects" row |
| Sidebar | Expand, collapse, switch recent project | Tree row |
| Sidebar | Open sequence layout (Play), pressed state | Kept on the active project row |
| Sidebar | Remove project (Studio only, or Recycle Bin) | Project "..." menu, same confirmation |
| Sidebar | Project plan with none, working, review, approved states | Tree row |
| Sidebar | New scene chat; Add scene | Tree rows |
| Sidebar | Open scene chat; open draft chat | Tree rows |
| Sidebar | Edit scene source; delete scene | Scene "..." menu |
| Sidebar | Delete draft chat, disabled while working | Draft "..." menu, reason shown |
| Sidebar | Parameters | "Settings" row |
| Sidebar | Hide, show, Ctrl/Cmd+B | Collapse button, rail button, same shortcut |
| Home | New project; Open project | Quiet buttons under the input |
| Chat | Prompt, Enter to send, Shift+Enter for a line | Same |
| Chat | Attach, confirm, remove LaTeX source with diagnostics | + panel, then a chip |
| Chat | Category, language, engine, duration (scene and project) | + panel |
| Chat | Plan mode | + panel, with a visible chip while on |
| Chat | Pin preview frames (at most two), unpin | + panel, then chips |
| Chat | Model; reasoning effort | Models selector |
| Chat | Soundtrack coverage ring | Beside the Models selector |
| Chat | HTML element selection chip, remove | Same |
| Chat | Fix mode, dismiss, fixes left | Same |
| Chat | Interview: choose, type, Generate plan, Skip questions | Same |
| Chat | Approve plan, revise plan, regenerate stale planning, retry planning | Same |
| Chat | Accept, reject, repair, retry render, retry code generation | Same |
| Chat | Stop generation; cancel preview render | Same |
| Chat | Suggested prompts and paging; suggested scenes, build, open | Same |
| Chat | Choose and apply project preset; update scene to project style | Same, and presets also in the editor |
| Chat | Artifact details, reasoning disclosure, diagnostics, project path | Same |
| Preview | Play, seek, fullscreen, download, cancel, hide, Ctrl/Cmd+T, outdated mark | Same |
| Preview | Final video, details, Show in folder, fullscreen | Same |
| HTML preview | Open, close, play, seek, object or group, areas, findings, clear, write follow-up, export | Same |
| Code | Scene list and search, edit, class selector, save, render, download, back, open runtime settings | Same |
| Code panel | Copy, expand, rejected or scene code toggle, attempts, issues, Fix with AI | Same |
| Editor | Export final video, blocked states | Top bar button |
| Editor | Render sequence preview; Final video; Show in folder | Top bar "..." menu |
| Editor | Close Sequence | "Back to chat" button in the top bar |
| Editor | Play, step, timecode, scrub, volume, fullscreen, retry preview | Transport bar and canvas |
| Editor | Timeline zoom in, out, fit, Ctrl+wheel | Right side of the transport bar |
| Editor | Reorder scenes, move slot, transitions, playhead, ruler seek, render missing scene | Timeline, same logic |
| Editor | Attach, clear, offset soundtrack; waveform; coverage warning, hold, silent tail | Timeline audio row |
| Jobs | Export and sequence progress, cancel | Same |
| Settings | All sections, search, Ctrl+S, discard, Save scene, Final video, Export | Same |
| Gates | Install, fallback, repair, cancel, recheck, open log, HTML setup; licence refresh, activate; update install, dismiss | Same |
| Errors | Render error details, logs, copy, clear, open runtime settings; toasts | Same |
| Dialogs | Create scene, name project, attach soundtrack, discard edits, save and export, 720p upgrade, style export | Same |

## Tests expected to change

Only where the design moves or renames a control. Assertions about behaviour stay.

- `App.test.tsx`: the sidebar toggle tests, on desktop and Mac, check the rail; the Sequence test expands the rail before choosing a scene; the composer test opens the + panel; Parameters is named Settings; Remove is reached through the menu; "New project" is looked up inside the home screen because the sidebar also has one.
- `App.html.test.tsx`: Settings naming, + panel.
- `Phase5Planning.test.tsx`: options, timer, effort, plan mode, pin and LaTeX controls are opened through the + panel or Models selector; delete, edit and remove through menus.
- `HtmlLayoutPreview.test.tsx`: the pin control is opened through the + panel. Nothing in `src/security/` changes.
- `SequenceWorkspace.test.tsx`: Render preview, Final video and the sidebar Play entry use the new locations.
- `modelCatalog.test.ts`: `resolveTheme` covers Light, Dark and System.

The final list, with reasons, goes in the ledger.

## Owner decisions

1. **Top bar zoom (2026-12-28):** none. Timeline zoom stays in the transport bar and the preview always fits.
2. **AI in the editor (2026-12-28):** none. The editor is a manual step.
3. **Minimum window (open, does not block the work):** `tauri.conf.json` allows 980x660. Unless the owner approves raising it to 1024x680, that file is not touched and the layout also supports 980x660 without clipping.
