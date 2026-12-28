# 0068: Studio shell look and app-wide theme model

Date: 2026-12-28

Status: Accepted and implemented on 2026-12-28.

Affected requirements: PRD 8.8 and 9.1-9.7; FR-082, FR-092 to FR-095, FR-113, FR-120;
new FR-130, FR-131, FR-132 and NFR-12.
Change: `redesign-studio-shell`.

## Context

The shell still uses the dark "Academia" look of Decision 0014, with hard-coded colours. The
theme choice added by Decision 0039 (per-role models) only recolours the Settings window. The
owner supplied a new design with a dark frame around a light editor, and asked for light and dark
versions of everything.

## Decision

- **Theme.** The app offers Dark (default), Light and System, with a Light/Dark switch in the
  sidebar and its rail. The whole app is always one or the other. System follows the OS. The preference stays in `localStorage` on this computer and is never
  project or host state. A previously saved choice is kept and now applies to the whole app.
- **Sidebar.** Collapsing it leaves a 40px rail instead of removing it. Edit, delete and remove
  actions move into a keyboard-accessible row menu. The tree shows only data that exists.
- **Home.** The app opens on a prompt. Sending without a project asks the user to create or open
  one, keeps the text, and never creates a project or sends the prompt on its own.
- **Editor.** The sequence page gains a right panel with project styles, so its player no longer
  uses the full width beside the sidebar. Opening the editor collapses the sidebar to the rail;
  leaving restores it. Editing is manual: the editor has no chat input and starts no AI task
  (owner, 2026-12-28). AI work on scenes stays in the chat screen, beside its Preview.
- **Styles.** The existing two presets can also be chosen from the editor. The rules of Decision
  0049 stand: a choice belongs to the Project plan, and an approved plan needs an explicit Apply.
- **Keyboard moves.** Scene order, scene start and soundtrack start, which needed a mouse before, can
  also be changed with the arrow keys (0.1 s steps, 1 s with Shift).
- **Banners.** Licence and update banners take their own row instead of covering controls.
- **No placeholders.** Controls in the mockup without working behaviour are not shown.

## Changed by the owner on 2026-12-28

The first version had a default look named Studio: dark sidebar and panels around a light editor. After
seeing the editor, the owner asked for one switch for the whole app because the mix was confusing.
Studio is removed. The `chrome` and `editor` token groups stay, because their greys differ, but they are
always light or dark together. An old saved `studio` value opens in Dark.

## Amends

- 0011: collapsing the sidebar, and where row actions live. The single project tree stands.
- 0014: the "Academia" look. `TimelinePanel` and `ProjectBar` stay hidden.
- 0024: the full-width player and always-expanded sidebar. Soundtrack, transition and timing rules stand.
- 0039 (per-role models): the Settings-only theme and token scope. Model rules stand.
- 0049: the preset picker appearing only in the Project plan chat.

Decision 0039 on retired templates stays in force. The panel is named "Styles" for that reason.

## Consequences

- Shell colours have one source, and a new screen works in both looks by using the tokens.
- Users who had saved a Settings theme will see it applied to the whole app.
- Two supplied colours are adjusted for contrast: light editor muted text becomes `#62686f`, and
  focus rings and accent text on dark surfaces use `#b07cf0`.
- The architecture boundary, CSP, HTML preview sandbox, commands and schemas do not change.
